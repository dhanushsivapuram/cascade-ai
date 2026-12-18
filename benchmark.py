from cascade import Graph, Node, Edge
from time import perf_counter
import json
import statistics

def run(size=10000):
    nodes=[Node(str(i),str(i),"Synthetic",10) for i in range(size)]
    edges=[Edge(str((i-1)//3),str(i),.98,1) for i in range(1,size)]
    graph=Graph(nodes,edges)
    times=[]
    for _ in range(5):
        start=perf_counter()
        result=graph.simulate("0",1,24)
        times.append((perf_counter()-start)*1000)
    return {"synthetic_nodes":size,"edges":len(edges),"affected":len(result["affected"]),"median_ms":round(statistics.median(times),2),"trials":5}
if __name__=="__main__": print(json.dumps(run(),indent=2))
