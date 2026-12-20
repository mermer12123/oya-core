"""BloxStrike-specific adaptive learner with persistent memory and simulated personality."""
from __future__ import annotations
import hashlib, json, math, os, random, re, tempfile
from pathlib import Path

ACTIONS=("w","a","s","d","wa","wd","sa","sd","space","look_left","look_right","look_up","look_down","wait")

class Brain:
    def __init__(self,profile,root=None,seed=None):
        self.profile=str(profile or "BloxStrike")[:100]
        base=Path(root) if root else Path(os.environ.get("LOCALAPPDATA",Path.home()/"AppData/Local"))/"OYA BRAIN"/"memory"
        safe=re.sub(r"[^a-zA-Z0-9_-]+","_",self.profile).strip("_") or "game"
        self.path=base/(safe.lower()+".json")
        stable=int(hashlib.sha256(self.profile.encode("utf-8")).hexdigest()[:8],16)
        self.rng=random.Random(seed if seed is not None else stable)
        self.traits={"curiosity":.72,"patience":.58,"caution":.46}
        self.q={}; self.visits={}; self.action_visits={}; self.human_action_visits={}
        self.steps=0; self.updates=0; self.reward_total=0.0; self.pending=None
        self.last_rewards=[]; self.mood="meraklı"; self.recent_actions=[]
        self.load()

    @property
    def epsilon(self): return max(.12,.42*math.exp(-self.steps/1800))

    @property
    def curiosity(self): return self.traits["curiosity"]

    def observe(self,state,change=0.0,action=None):
        """Record a human-played visual state and the movement the user chose."""
        seen=self.visits.get(state,0)
        self.visits[state]=seen+1
        if action in ACTIONS and action != "wait":
            row=self.human_action_visits.setdefault(state,{})
            row[action]=row.get(action,0)+1
        self.steps+=1
        self.reward_total+=max(0.0,min(1.0,float(change)))
        if seen==0: self.mood="meraklı"
        elif change>.04: self.mood="heyecanlı"
        else: self.mood="sakin"
        self.updates+=1
        return seen==0

    def choose(self,state,allowed_actions=None,avoid_actions=()):
        actions=tuple(allowed_actions or ACTIONS[:-1])
        blocked=set(avoid_actions)
        if "wait" in actions and len(actions)>1 and self.steps % 5 != 4:
            blocked.add("wait")
        preferred=tuple(a for a in actions if a not in blocked)
        if preferred: actions=preferred
        row=self.q.setdefault(state,{})
        totals={}
        for action_row in self.action_visits.values():
            for name,count in action_row.items():
                totals[name]=totals.get(name,0)+count
        scores={}
        for action in actions:
            state_count=self.action_visits.get(state,{}).get(action,0)
            global_count=totals.get(action,0)
            novelty=self.curiosity/math.sqrt(1+state_count)
            global_balance=.42/math.sqrt(1+global_count)
            repetition=.32*self.recent_actions[-3:].count(action)
            observed=self.human_action_visits.get(state,{})
            observed_total=sum(observed.get(a,0) for a in actions)
            learned_preference=(1.6*observed.get(action,0)/observed_total) if observed_total else 0.0
            scores[action]=float(row.get(action,0.0))+novelty+global_balance+learned_preference-repetition
        observed=self.human_action_visits.get(state,{})
        observed_best=max((observed.get(a,0) for a in actions),default=0)
        if observed_best>0:
            candidates=[a for a in actions if observed.get(a,0)==observed_best]
            action=max(candidates,key=lambda a:scores[a])
            self.pending=(state,action,actions)
            self.steps+=1
            return action
        if self.rng.random()<self.epsilon:
            least_used=min(totals.get(a,0) for a in actions)
            candidates=[a for a in actions if totals.get(a,0)<=least_used+2]
            action=self.rng.choice(candidates or list(actions))
        else:
            best=max(scores.values(),default=0.0)
            action=self.rng.choice([a for a in actions if scores[a]>=best-1e-9])
        self.pending=(state,action,actions)
        self.steps+=1
        return action

    def learn(self,next_state,change,repeated_action=False,allowed_actions=None):
        if self.pending is None: return 0.0
        state,action,pending_actions=self.pending
        actions=tuple(allowed_actions or pending_actions)
        seen=self.visits.get(next_state,0)
        novelty_bonus=(.055*self.curiosity)/math.sqrt(1+seen)
        reward=min(.14,max(0.0,change)*.20)/math.sqrt(1+seen)+novelty_bonus
        if change<.012: reward-=.055
        if repeated_action: reward-=.10
        row=self.q.setdefault(state,{})
        future=self.q.get(next_state,{})
        next_best=max((float(future.get(a,0.0)) for a in actions),default=0.0)
        old=float(row.get(action,0.0))
        row[action]=max(-5.0,min(5.0,old+.12*(reward+.88*next_best-old)))
        self.visits[next_state]=seen+1
        action_row=self.action_visits.setdefault(state,{})
        action_row[action]=action_row.get(action,0)+1
        self.recent_actions.append(action)
        self.recent_actions=self.recent_actions[-8:]
        self.pending=None; self.updates+=1; self.reward_total+=reward
        self.last_rewards.append(reward); self.last_rewards=self.last_rewards[-12:]
        average=sum(self.last_rewards)/len(self.last_rewards)
        if average>.025: self.mood="heyecanlı"
        elif average<-.035: self.mood="sabırsız"
        elif seen==0: self.mood="meraklı"
        else: self.mood="sakin"
        return reward

    def save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        data={"version":3,"profile":self.profile,"steps":self.steps,"updates":self.updates,
              "reward_total":self.reward_total,"q":self.q,"visits":self.visits,
              "action_visits":self.action_visits,"human_action_visits":self.human_action_visits,"traits":self.traits,"mood":self.mood,
              "recent_actions":self.recent_actions,"last_rewards":self.last_rewards}
        fd,tmp=tempfile.mkstemp(prefix="oya_",suffix=".tmp",dir=str(self.path.parent))
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(data,f,ensure_ascii=False,separators=(",",":"))
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)

    def load(self):
        try:
            data=json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("version") not in (1,2,3): return
            self.steps=max(0,int(data.get("steps",0))); self.updates=max(0,int(data.get("updates",0)))
            self.reward_total=float(data.get("reward_total",0.0))
            self.q={str(s):{str(a):float(v) for a,v in row.items() if a in ACTIONS}
                    for s,row in data.get("q",{}).items() if isinstance(row,dict)}
            self.visits={str(s):max(0,int(n)) for s,n in data.get("visits",{}).items()}
            if data.get("version") in (2,3):
                self.action_visits={str(s):{str(a):max(0,int(n)) for a,n in row.items() if a in ACTIONS}
                                    for s,row in data.get("action_visits",{}).items() if isinstance(row,dict)}
                if data.get("version")==3:
                    self.human_action_visits={str(s):{str(a):max(0,int(n)) for a,n in row.items() if a in ACTIONS}
                                              for s,row in data.get("human_action_visits",{}).items() if isinstance(row,dict)}
                for key in self.traits:
                    self.traits[key]=max(0.0,min(1.0,float(data.get("traits",{}).get(key,self.traits[key]))))
                self.mood=str(data.get("mood","meraklı"))[:24]
                self.recent_actions=[a for a in data.get("recent_actions",[]) if a in ACTIONS][-8:]
                self.last_rewards=[float(x) for x in data.get("last_rewards",[])][-12:]
        except (OSError,ValueError,TypeError,json.JSONDecodeError):
            self.q,self.visits,self.action_visits={}, {}, {}
            self.steps=self.updates=0; self.reward_total=0.0
