"""Offline multilingual retrieval. Store hashes and vectors only in the private folder."""
import hashlib, re, sqlite3, sys, threading
from contextlib import closing
from pathlib import Path

def safe_title(text):
    text = " ".join(str(text).split())
    if len(text)<14 or text.startswith(("<","{","[","#","You are ","This is a non-interactive")):
        return ""
    if re.search(r"(?i)password|senha|token|api.key|bearer|https?://|@|[A-Za-z0-9_-]{32,}|[A-Z]:\\",text):
        return ""
    text = re.split(r"(?<=[.?!])\s",text,maxsplit=1)[0]
    return text if len(text)<=94 else text[:94].rsplit(" ",1)[0]+"…"

class Search:
    def __init__(self, folder):
        self.folder=Path(folder)
        self.lock=threading.Lock()
        self.model=None

    def start(self):
        if self.model is not None:
            return
        import numpy as np
        import onnxruntime as ort
        lib=str(self.folder/"lib")
        if lib not in sys.path:
            sys.path.insert(0,lib)
        from tokenizers import Tokenizer
        self.np=np
        self.tok=Tokenizer.from_file(str(self.folder/"tokenizer.json"))
        self.tok.enable_truncation(max_length=96)
        self.tok.enable_padding(pad_id=self.tok.token_to_id("<pad>") or 1,pad_token="<pad>")
        opt=ort.SessionOptions()
        opt.intra_op_num_threads=3
        opt.inter_op_num_threads=1
        opt.add_session_config_entry("session.intra_op.allow_spinning","0")
        self.model=ort.InferenceSession(str(self.folder/"model_quantized.onnx"),opt,providers=["CPUExecutionProvider"])

    def encode(self, texts):
        self.start()
        np=self.np
        tokens=self.tok.encode_batch(texts)
        ids=np.array([t.ids for t in tokens],dtype=np.int64)
        mask=np.array([t.attention_mask for t in tokens],dtype=np.int64)
        inputs={"input_ids":ids,"attention_mask":mask,"token_type_ids":np.zeros_like(ids)}
        output=self.model.run(None,{x.name:inputs[x.name] for x in self.model.get_inputs()})[0]
        if output.ndim==3:
            output=(output*mask[...,None]).sum(1)/np.maximum(mask.sum(1,keepdims=True),1)
        return (output/np.maximum(np.linalg.norm(output,axis=1,keepdims=True),1e-8)).astype("float32")

    def rank(self,query,docs,progress=lambda *_:None,stop=lambda:False):
        if not docs:return []
        with self.lock, closing(sqlite3.connect(self.folder/"index.sqlite",timeout=10)) as db:
            self.start()
            db.execute("create table if not exists vectors (digest text primary key,v blob)")
            keys={i:hashlib.sha256(("mini-v1 "+v).encode()).hexdigest() for i,v in docs.items()}
            cache={k:self.np.frombuffer(b,dtype="float32") for k,b in db.execute("select digest,v from vectors") if len(b)==384*4}
            unseen={v:docs[i] for i,v in keys.items() if v not in cache}
            todo=list(unseen)
            for pos in range(0,len(todo),16):
                if stop():return []
                batch=todo[pos:pos+16]
                vs=self.encode([unseen[k] for k in batch])
                for k,v in zip(batch,vs):
                    cache[k]=v
                    db.execute("insert or replace into vectors values (?,?)",(k,v.tobytes()))
                db.commit()
                progress(min(pos+16,len(todo)),len(todo))
            if stop():return []
            scores=self.np.stack([cache[k] for k in keys.values()])@self.encode([query])[0]
            return sorted(zip(keys,scores.tolist()),key=lambda x:-x[1])

    def suggest(self, messages):
        choices=list(dict.fromkeys(filter(None,map(safe_title,messages))))[-12:]
        if len(choices)<2:return next(iter(choices),"")
        with self.lock:
            vectors=self.encode(choices)
            scores=vectors@vectors.mean(0)+self.np.linspace(0,0.13,len(choices))
            return choices[int(scores.argmax())]
