"""注册面试节点和路由。调用方提供检查点存储，测试可使用独立数据库。"""
from langgraph.graph import END, START, StateGraph

from .nodes.analyze_candidate import analyze_candidate
from .nodes.evaluate_answer import evaluate_answer
from .nodes.generate_question import generate_question
from .nodes.generate_report import generate_report
from .nodes.progress import set_continue, update_interview_round
from .nodes.save_interview import save_interview
from .nodes.switch_topic import switch_topic
from .router import route_interview
from .state import InterviewState


def build_graph(checkpointer):
    graph = StateGraph(InterviewState)
    # 已保存的会话通过节点名恢复，修改名称时需兼容旧检查点。
    graph.add_node("分析面试者的简历与职位信息", analyze_candidate)
    graph.add_node("生成面试问题", generate_question)
    graph.add_node("评估回答质量", evaluate_answer)
    graph.add_node("更新回答次数", update_interview_round)
    graph.add_node("更新历史数据", save_interview)
    graph.add_node("选择新技术方向", switch_topic)
    graph.add_node("生成个人报告", generate_report)
    graph.add_node("继续追问", set_continue)

    graph.add_edge(START, "分析面试者的简历与职位信息")
    graph.add_edge("分析面试者的简历与职位信息", "生成面试问题")
    graph.add_edge("生成面试问题", "评估回答质量")
    graph.add_edge("评估回答质量", "更新历史数据")
    graph.add_edge("更新历史数据", "更新回答次数")
    graph.add_conditional_edges(
        "更新回答次数", route_interview,
        {"continue": "继续追问", "switch_topic": "选择新技术方向", "end": "生成个人报告"},
    )
    graph.add_edge("选择新技术方向", "生成面试问题")
    graph.add_edge("继续追问", "生成面试问题")
    graph.add_edge("生成个人报告", END)
    return graph.compile(checkpointer=checkpointer, interrupt_before=["评估回答质量"])
