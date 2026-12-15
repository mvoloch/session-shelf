import unittest

from copy_groups import annotate


SESSION = '47b22909-983a-4b12-a2c3-4e5d22d23405'


def thread(uid=0, **changes):
    row = dict(uid=uid, id='thread:synthetic', source='T3 · Codex', connector='T3',
               profile='Default', kind='t3', provider='codex', launch=True,
               project='T3 project', title='Identical title')
    row.update(changes)
    return row


def native(uid=1, **changes):
    row = dict(uid=uid, id=SESSION, source='Codex · Default', connector='Codex',
               profile='Default', kind='native', launch=False, project='Native project',
               title='Identical title')
    row.update(changes)
    return row


def binding(provider='codex', ident='thread:synthetic', strength='strong'):
    return {SESSION: {(provider, ident, strength)}}


class CopyGroupsTest(unittest.TestCase):
    def test_exact_default_binding_adds_only_display_fields(self):
        owner = thread()
        copy = native(title='Different title')
        configured = native(2, source='Codex · Configured', profile='Configured')
        rows = [owner, copy, configured]
        annotate(rows, binding())
        self.assertEqual(rows, [thread(copyUids=[1]),
                                native(title='Different title', mirror=True, primaryUid=0),
                                native(2, source='Codex · Configured', profile='Configured')])

    def test_claude_default_provider_pairs_with_claude_code_default(self):
        owner = thread(source='T3 · Claude', provider='claudeAgent', archived=True)
        copy = native(source='Claude Code · Default', connector='Claude Code', archived=True)
        annotate([owner, copy], binding(provider='claudeAgent'))
        self.assertEqual(owner['copyUids'], [1])
        self.assertEqual(copy['primaryUid'], 0)

    def test_uncertain_ownership_leaves_rows_untouched(self):
        scenarios = [
            ([thread(), native()], {}),
            ([thread(), native()], binding(strength='weak')),
            ([thread(), native()], binding(ident='thread:deleted')),
            ([thread(), native()], {SESSION: {
                ('codex', 'thread:synthetic', 'strong'), ('codex', 'thread:deleted', 'strong')}}),
            ([thread(), native()], binding(provider='claudeAgent')),
            ([thread(provider='custom-account'), native()], binding()),
            ([thread(provider='claudeAgent_claude_corp'),
              native(source='Claude Code · Default', connector='Claude Code')],
             binding(provider='claudeAgent_claude_corp')),
            ([thread(), native(profile='Configured')], binding()),
            ([thread(), native(id=SESSION.upper())], binding()),
            ([thread(conflict=True), native()], binding()),
            ([thread(hidden=True), native()], binding()),
            ([thread(archived=True), native()], binding()),
            ([thread(), native(star=True)], binding()),
            ([thread(), native(conflict=True)], binding()),
            ([thread(), native(), native(2)], binding()),
            ([thread(), thread(2), native()], binding()),
        ]
        for rows, origins in scenarios:
            with self.subTest(rows=rows, origins=origins):
                before = [dict(row) for row in rows]
                annotate(rows, origins)
                self.assertEqual(rows, before)

    def test_existing_copy_uses_unique_unconflicted_source_and_id(self):
        primary = native()
        copy = native(2, mirror=True)
        unrelated = native(3, mirror=True, profile='Configured')
        rows = [copy, primary, unrelated]
        annotate(rows, {})
        annotate(rows, {})
        self.assertEqual(primary['copyUids'], [2])
        self.assertEqual(copy['primaryUid'], 1)
        self.assertNotIn('primaryUid', unrelated)

    def test_existing_copy_skips_conflicts_and_multiple_principals(self):
        copy = native(2, mirror=True)
        annotate([native(conflict=True), copy], {})
        annotate([native(), native(3), copy], {})
        self.assertNotIn('primaryUid', copy)


if __name__ == '__main__':
    unittest.main()
