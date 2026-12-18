"""Deterministic dependency propagation and intervention planning."""
from collections import defaultdict, deque
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class Node:
    id: str
    name: str
    department: str
    loss_per_hour: float

@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    weight: float
    delay: int

class Graph:
    def __init__(self, nodes, edges):
        self.nodes = {n.id: n for n in nodes}
        if len(self.nodes) != len(nodes) or not nodes:
            raise ValueError("Node IDs must be unique and nonempty")
        self.edges = edges
        self.outgoing = defaultdict(list)
        for n in nodes:
            if not math.isfinite(n.loss_per_hour) or n.loss_per_hour < 0:
                raise ValueError("Invalid hourly loss")
        for e in edges:
            if e.source not in self.nodes or e.target not in self.nodes or not 0 <= e.weight <= 1 or e.delay < 1:
                raise ValueError("Invalid dependency")
            self.outgoing[e.source].append(e)

    def simulate(self, source, severity=1.0, horizon=24, intervention=None):
        if source not in self.nodes or not 0 <= severity <= 1 or not 1 <= horizon <= 168:
            raise ValueError("Invalid scenario")
        mitigation = intervention or {}
        if any(k not in self.nodes or not 0 <= v <= 1 for k,v in mitigation.items()):
            raise ValueError("Invalid mitigation")
        events = defaultdict(dict)
        events[0][source] = severity
        current = {}
        arrival = {}
        loss = defaultdict(float)
        timeline = []
        for hour in range(horizon):
            for identifier, signal in events.pop(hour, {}).items():
                impact = signal * (1 - mitigation.get(identifier, 0))
                if impact <= current.get(identifier, 0) + 1e-10:
                    continue
                current[identifier] = impact
                arrival.setdefault(identifier, hour)
                for edge in self.outgoing[identifier]:
                    t = hour + edge.delay
                    if t < horizon:
                        events[t][edge.target] = max(events[t].get(edge.target,0), impact * edge.weight)
            hourly = 0
            for identifier, impact in current.items():
                cost = impact * self.nodes[identifier].loss_per_hour
                loss[identifier] += cost
                hourly += cost
            timeline.append(round(hourly,2))
        return {"loss":round(sum(loss.values()),2),"timeline":timeline,"affected":[{"id":i,"name":self.nodes[i].name,"department":self.nodes[i].department,"arrival":arrival[i],"severity":round(current[i],3),"loss":round(loss[i],2)} for i in sorted(current,key=lambda k: -loss[k])]}

    def plan(self, source, severity, horizon, budget=25000):
        baseline = self.simulate(source,severity,horizon)
        options = []
        for row in baseline["affected"]:
            identifier = row["id"]
            if identifier == source:
                continue
            cost = max(500, self.nodes[identifier].loss_per_hour * 2)
            if cost > budget:
                continue
            after = self.simulate(source,severity,horizon,{identifier:0.75})
            saved = baseline["loss"] - after["loss"]
            options.append({"id":identifier,"name":row["name"],"cost":round(cost,2),"avoided_loss":round(saved,2),"net_benefit":round(saved-cost,2),"remaining_loss":after["loss"]})
        return sorted(options,key=lambda o:-o["net_benefit"])[:5]

def demo():
    nodes = [Node("supplier","Semiconductor supplier","Procurement",1500),Node("warehouse","Parts warehouse","Logistics",900),Node("line-a","Assembly line A","Manufacturing",4200),Node("line-b","Assembly line B","Manufacturing",3000),Node("quality","Quality checks","Manufacturing",800),Node("dispatch","Order dispatch","Logistics",2400),Node("retail","Retail accounts","Sales",3500),Node("enterprise","Enterprise orders","Sales",5200),Node("cash","Cash collection","Finance",1800),Node("support","Customer support","Service",1100)]
    edges = [Edge("supplier","warehouse",.9,2),Edge("warehouse","line-a",.95,3),Edge("warehouse","line-b",.7,4),Edge("line-a","quality",.8,1),Edge("line-b","quality",.75,1),Edge("quality","dispatch",.85,2),Edge("dispatch","retail",.8,2),Edge("dispatch","enterprise",.9,3),Edge("enterprise","cash",.7,4),Edge("retail","cash",.5,3),Edge("enterprise","support",.6,1)]
    return Graph(nodes, edges)
