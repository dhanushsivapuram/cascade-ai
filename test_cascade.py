import unittest
from cascade import Graph, Node, Edge, demo

class CascadeTests(unittest.TestCase):
    def test_delay_and_loss(self):
        graph = Graph([Node("a","A","A",10),Node("b","B","B",20)],[Edge("a","b",.5,2)])
        result = graph.simulate("a",1,4)
        self.assertEqual(result["loss"],60)
        self.assertEqual(result["timeline"],[10,10,20,20])
    def test_cycle_terminates(self):
        graph = Graph([Node("a","A","A",10),Node("b","B","B",20)],[Edge("a","b",1,1),Edge("b","a",1,1)])
        self.assertEqual(graph.simulate("a",1,3)["loss"],70)
    def test_parallel_paths_max(self):
        graph = Graph([Node(x,x,x,1) for x in "abc"],[Edge("a","b",.8,1),Edge("a","c",.5,2),Edge("b","c",.8,1)])
        self.assertEqual(next(x for x in graph.simulate("a",1,3)["affected"] if x["id"]=="c")["severity"],.64)
    def test_mitigation(self):
        graph=demo()
        self.assertLess(graph.simulate("supplier",1,24,{"warehouse":.75})["loss"],graph.simulate("supplier",1,24)["loss"])
    def test_zero(self):
        self.assertEqual(demo().simulate("supplier",0,24)["loss"],0)
    def test_invalid(self):
        with self.assertRaises(ValueError): demo().simulate("bad")
    def test_budget(self):
        self.assertEqual(demo().plan("supplier",1,24,0),[])
    def test_ranked(self):
        options=demo().plan("supplier",1,24)
        self.assertEqual(options,sorted(options,key=lambda x:-x["net_benefit"]))

if __name__=="__main__": unittest.main()
