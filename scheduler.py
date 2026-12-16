"""Manage the opt-in Windows assessment trigger."""
import argparse
import base64
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET

_REQUEST = 'SESSION_SHELF_SCHEDULER_REQUEST'
_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$r = $env:SESSION_SHELF_SCHEDULER_REQUEST | ConvertFrom-Json
$sid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
if ($sid -in @('S-1-5-18', 'S-1-5-19', 'S-1-5-20')) { throw 'Use an interactive user.' }
$name = 'Session Shelf Daily Assessment ' + $sid + ' ' + $r.installation
$source = 'Session Shelf daily assessment v1 ' + $r.installation
if ($r.care) {
    $name = 'Session Shelf Daily Care ' + $sid + ' ' + $r.installation
    $source = 'Session Shelf daily care v1 ' + $r.installation
}
$service = New-Object -ComObject Schedule.Service
$service.Connect()
$folder = $service.GetFolder('\')
$task = $null
try {
    $task = $folder.GetTask($name)
} catch {
    $failure = $_.Exception
    while ($failure -and $failure.HResult -ne -2147024894) {
        $failure = $failure.InnerException
    }
    if (-not $failure) { throw }
}
$owned = $false
if ($task) {
    $originalXml = $task.Xml
    $d = $task.Definition
    $p = $d.Principal
    $owner = $p.UserId
    if ($owner -and $owner -notmatch '^S-1-') {
        try {
            $account = New-Object System.Security.Principal.NTAccount($owner)
            $owner = $account.Translate([System.Security.Principal.SecurityIdentifier]).Value
        } catch { $owner = '' }
    }
    if ($d.Actions.Count -eq 1) {
        $a = $d.Actions.Item(1)
        $owned = ($d.RegistrationInfo.Source -ceq $source -and
                  $d.RegistrationInfo.Author -ceq $sid -and
                  $owner -eq $sid -and $p.LogonType -eq 3 -and
                  $p.RunLevel -eq 0 -and $a.Type -eq 0 -and
                  $a.Path -ieq $r.pythonw -and $a.Arguments -ceq $r.arguments -and
                  $a.WorkingDirectory -ieq $r.directory)
    }
}
$result = [ordered]@{name = $name; state = 'absent'; changed = $false}
if ($task) {
    if ($owned) {
        $result.state = 'installed'
        $result.enabled = $task.Enabled
        $result.last_result = $task.LastTaskResult
    } else {
        $result.state = 'conflict'
    }
}
if ($r.command -eq 'install' -and -not $task -and $r.apply) {
    [xml]$xml = $r.xml
    $ns = New-Object System.Xml.XmlNamespaceManager($xml.NameTable)
    $ns.AddNamespace('t', $xml.DocumentElement.NamespaceURI)
    $xml.SelectSingleNode('//t:Author', $ns).InnerText = $sid
    $xml.SelectSingleNode('//t:Source', $ns).InnerText = $source
    $xml.SelectSingleNode('//t:URI', $ns).InnerText = '\' + $name
    foreach ($node in $xml.SelectNodes('//t:UserId', $ns)) { $node.InnerText = $sid }
    # TASK_CREATE (2) deliberately omits the update flag.
    $null = $folder.RegisterTask($name, $xml.OuterXml, 2, $sid, $null, 3, $null)
    $result.state = 'installed'
    $result.enabled = $true
    $result.changed = $true
} elseif ($r.command -eq 'remove' -and $owned -and $r.apply) {
    if ($folder.GetTask($name).Xml -cne $originalXml) {
        throw 'The task was replaced while checking ownership.'
    }
    $folder.DeleteTask($name, 0)
    $result.state = 'absent'
    $result.Remove('enabled')
    $result.Remove('last_result')
    $result.changed = $true
}
$result | ConvertTo-Json -Compress
"""


def _task_xml(pythonw, arguments, directory, start):
    task = ET.Element('Task', {'version': '1.2',
                              'xmlns': 'http://schemas.microsoft.com/windows/2004/02/mit/task'})
    registration = ET.SubElement(task, 'RegistrationInfo')
    for key in ('Author', 'Source', 'URI'):
        ET.SubElement(registration, key)
    ET.SubElement(registration, 'Description').text = 'Report-only daily assessment for this user.'
    triggers = ET.SubElement(task, 'Triggers')
    hourly = ET.SubElement(triggers, 'TimeTrigger')
    repetition = ET.SubElement(hourly, 'Repetition')
    ET.SubElement(repetition, 'Interval').text = 'PT1H'
    ET.SubElement(hourly, 'StartBoundary').text = start
    logon = ET.SubElement(triggers, 'LogonTrigger')
    ET.SubElement(logon, 'UserId')
    principals = ET.SubElement(task, 'Principals')
    principal = ET.SubElement(principals, 'Principal', {'id': 'CurrentUser'})
    ET.SubElement(principal, 'UserId')
    ET.SubElement(principal, 'LogonType').text = 'InteractiveToken'
    ET.SubElement(principal, 'RunLevel').text = 'LeastPrivilege'
    settings = ET.SubElement(task, 'Settings')
    for key, value in {
        'MultipleInstancesPolicy': 'IgnoreNew',
        'DisallowStartIfOnBatteries': 'false',
        'StopIfGoingOnBatteries': 'false',
        'StartWhenAvailable': 'true',
        'Hidden': 'true',
        'ExecutionTimeLimit': 'PT0S',
    }.items():
        ET.SubElement(settings, key).text = value
    actions = ET.SubElement(task, 'Actions', {'Context': 'CurrentUser'})
    action = ET.SubElement(actions, 'Exec')
    ET.SubElement(action, 'Command').text = str(pythonw)
    ET.SubElement(action, 'Arguments').text = arguments
    ET.SubElement(action, 'WorkingDirectory').text = str(directory)
    return ET.tostring(task, encoding='unicode')


def _native(request):
    executable = (Path(os.environ['SystemRoot']) / 'System32' / 'WindowsPowerShell'
                  / 'v1.0' / 'powershell.exe')
    script = base64.b64encode(_SCRIPT.encode('utf-16-le')).decode('ascii')
    process = subprocess.run(
        [str(executable), '-NoProfile', '-NonInteractive', '-EncodedCommand', script],
        env={**os.environ, _REQUEST: json.dumps(request)},
        encoding='utf-8', errors='replace', capture_output=True, timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW, check=False,
    )
    if process.returncode:
        raise RuntimeError('Windows Task Scheduler rejected the request. Check task status and service permissions.')
    return json.loads(process.stdout)


CARE_ENTRY = Path(__file__).resolve().with_name('desktop.py')


def care_id():
    entry = Path(sys.executable).resolve() if getattr(sys,'frozen',False) else CARE_ENTRY.resolve()
    return hashlib.sha256(os.path.normcase(str(entry)).encode()).hexdigest()[:20]


def manage(command, *, apply=False, care=False):
    """Only an explicit apply request can install or remove the owned task."""
    if sys.platform != 'win32':
        raise RuntimeError('The desktop scheduler requires Windows.')
    if (type(apply) is not bool or command not in {'install', 'status', 'remove'}
            or (command == 'status' and apply)):
        raise ValueError('Invalid scheduler operation.')
    jobs = Path(__file__).resolve().with_name('jobs.py')
    pythonw = Path(sys.executable).with_name('pythonw.exe').resolve()
    frozen = getattr(sys,'frozen',False)
    if care: jobs = CARE_ENTRY.resolve()
    if frozen:
        pythonw = jobs = Path(sys.executable).resolve()
    if command == 'install':
        if not (jobs.is_file() and pythonw.is_file()):
            raise ValueError('pythonw.exe and jobs.py must both be available.')
        if '%' in str(jobs) or '%' in str(pythonw):
            raise ValueError('Task Scheduler expands percent signs in action paths.')
    arguments = '--tick' if frozen else subprocess.list2cmdline(['-B', str(jobs), 'tick'])
    if care:
        flags = ['-I','-B'] if jobs.suffix == '.pyw' else ['-B']
        arguments = '--daily-care' if frozen else subprocess.list2cmdline([*flags, str(jobs), '--daily-care'])
    installation = hashlib.sha256(os.path.normcase(str(jobs)).encode()).hexdigest()[:20]
    request = dict(command=command, apply=apply, installation=installation,
                   pythonw=str(pythonw), arguments=arguments, directory=str(jobs.parent))
    if command == 'install':
        start = datetime.now().replace(second=0, microsecond=0).isoformat()
        request['xml'] = _task_xml(pythonw, arguments, jobs.parent, start)
    if care:
        request['care'] = True
        if command == 'install':
            start = datetime.now().replace(minute=0,second=0,microsecond=0).isoformat()
            request['xml'] = _task_xml(pythonw, arguments, jobs.parent, start).replace(
                'Report-only daily assessment for this user.', 'Run opted-in Daily care for this user.')
    result = _native(request)
    if apply and result['state'] == 'conflict':
        raise RuntimeError('The existing task does not belong to this installation.')
    result.update(preview=command != 'status' and not apply, command=command)
    if command == 'install':
        result.update(executable=str(pythonw), arguments=arguments, trigger='hourly and at user logon')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('install', 'status', 'remove'))
    parser.add_argument('--apply', action='store_true', help='Apply the requested install or removal.')
    args = parser.parse_args()
    try:
        print(json.dumps(manage(args.command, apply=args.apply), ensure_ascii=False))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()
