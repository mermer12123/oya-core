"""Original tabular reinforcement learner with persistent per-game experience."""
from __future__ import annotations
import json, math, os, random, re, tempfile
from pathlib import Path

ACTIONS=("w","a","s","d","wa","wd","sa","sd","space","look_left","look_right","look_up","look_down","wait")

class Brain:
    def __init__(self,profile,root=None,seed=None):
        self.profile=str(profile or "Roblox")[:100]
        base=Path(root) if root else Path(os.environ.get("LOCALAPPDATA",Path.home()/"AppData/Local"))/"OYA BRAIN"/"memory"
        safe=re.sub(r"[^a-zA-Z0-9_-]+","_",self.profile).strip("_") or "game"
        self.path=base/(safe.lower()+".json")
        self.rng=random.Random(seed); self.q={}; self.visits={}
        self.steps=0; self.updates=0; self.reward_total=0.0; self.pending=None
        self.load()

    @property
    def epsilon(self): return max(.06,.45*math.exp(-self.steps/900))

    def choose(self,state,allowed_actions=None,avoid_actions=()):
        actions=tuple(allowed_actions or ACTIONS[:-1])
        preferred=tuple(a for a in actions if a not in set(avoid_actions))
        if preferred: actions=preferred
        row=self.q.setdefault(state,{})
        if self.rng.random()<self.epsilon:
            action=self.rng.choice(actions)
        else:
            best=max((float(row.get(a,0.0)) for a in actions),default=0.0)
            action=self.rng.choice([a for a in actions if float(row.get(a,0.0))==best])
        self.pending=(state,action,actions); self.steps+=1
        return action

    def learn(self,next_state,change,repeated_action=False,allowed_actions=None):
        if self.pending is None: return 0.0
        state,action,pending_actions=self.pending
        actions=tuple(allowed_actions or pending_actions)
        seen=self.visits.get(next_state,0)
        # Screen movement is only a weak exploration signal, never treated as success.
        reward=min(.14,change*.20)/math.sqrt(1+seen)
        if change<.012: reward-=.08
        if repeated_action: reward-=.12
        row=self.q.setdefault(state,{})
        future=self.q.get(next_state,{})
        next_best=max((float(future.get(a,0.0)) for a in actions),default=0.0)
        old=float(row.get(action,0.0))
        row[action]=max(-5.0,min(5.0,old+.12*(reward+.88*next_best-old)))
        self.visits[next_state]=seen+1; self.pending=None
        self.updates+=1; self.reward_total+=reward
        return reward

    def save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        data={"version":1,"profile":self.profile,"steps":self.steps,"updates":self.updates,
              "reward_total":self.reward_total,"q":self.q,"visits":self.visits}
        fd,tmp=tempfile.mkstemp(prefix="oya_",suffix=".tmp",dir=str(self.path.parent))
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(data,f,ensure_ascii=False,separators=(",",":"))
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)

    def load(self):
        try:
            data=json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("version")!=1: return
            self.steps=max(0,int(data.get("steps",0))); self.updates=max(0,int(data.get("updates",0)))
            self.reward_total=float(data.get("reward_total",0.0))
            self.q={str(s):{str(a):float(v) for a,v in row.items() if a in ACTIONS}
                    for s,row in data.get("q",{}).items() if isinstance(row,dict)}
            self.visits={str(s):max(0,int(n)) for s,n in data.get("visits",{}).items()}
        except (OSError,ValueError,TypeError,json.JSONDecodeError):
            self.q,self.visits={},{}; self.steps=self.updates=0; self.reward_total=0.0
