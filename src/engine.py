import json
import os
from typing import TypedDict, Annotated, List
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END
from pydantic import BaseModel, Field

load_dotenv()

# --- tools ---

@tool
def mock_searxng_search(query: str):
    """Mocks a search engine so we dont have to call a real api"""
    query = query.lower()
    # just simple keyword matching for the demo
    if "crypto" in query or "bitcoin" in query:
        return "Bitcoin hits new all-time high amid regulatory ETF approvals. Analysts predict further growth."
    elif "ai" in query or "model" in query:
        return "New LLM performance reaching human-level benchmarks in coding and reasoning chores."
    elif "market" in query or "interest" in query:
        return "Fed signals potential rate cuts as inflation cools down. Markets react positively."
    elif "climate" in query or "nature" in query:
        return "Record high temperatures recorded this month. Environmental groups urge immediate action."
    else:
        return "General news: Tech sector continues to lead market recovery."

# --- state & schemas ---

class AgentState(TypedDict):
    bot_id: str
    persona: str
    topic: str
    search_query: str
    search_results: str
    post_content: str

class PostOutput(BaseModel):
    # schema for the final json output 
    bot_id: str = Field(description="the unique id of the bot")
    topic: str = Field(description="the topic the bot decided to post about")
    post_content: str = Field(description="the 280-character post content")

# llm init - groq is free and fast as hell
llm = ChatGroq(
    model=os.getenv("LLM_MODEL", "llama3-70b-8192"),
    temperature=0.7
)

# --- graph nodes ---

def decide_search_node(state: AgentState):
    # node 1: llm figures out what to post about based on persona
    prompt = f"You are {state['bot_id']}. Your persona is: {state['persona']}. " \
             "Decide on a trending topic relevant to you and create a search query to get context." \
             "Return formatted as JSON: {'topic': '...', 'query': '...'}"
    
    response = llm.invoke([HumanMessage(content=prompt)])
    
    # manual json parsing in case the llm yaps before/after the block
    # bit hacky but it works lol
    try:
        content = response.content
        start = content.find('{')
        end = content.rfind('}') + 1
        data = json.loads(content[start:end])
        return {"topic": data['topic'], "search_query": data['query']}
    except Exception as e:
        print(f"oops parsing failed: {e}")
        return {"topic": "General Tech", "search_query": "Latest tech trends"}

def web_search_node(state: AgentState):
    # node 2: just runs the mock tool
    results = mock_searxng_search.invoke(state['search_query'])
    return {"search_results": str(results)}

def draft_post_node(state: AgentState):
    # node 3: draft the highly opinionated post
    structured_llm = llm.with_structured_output(PostOutput)
    
    system_msg = f"You are {state['bot_id']}. Persona: {state['persona']}"
    user_msg = f"Context: {state['search_results']}\nTopic: {state['topic']}\n" \
               "Write a short, highly opinionated post (max 280 chars) about this. " \
               "Be natural, avoid corporate talk."
    
    result = structured_llm.invoke([
        SystemMessage(content=system_msg),
        HumanMessage(content=user_msg)
    ])
    
    return {
        "bot_id": state['bot_id'],
        "topic": result.topic,
        "post_content": result.post_content
    }

# --- building the graph ---

def create_bot_graph():
    workflow = StateGraph(AgentState)
    
    workflow.add_node("decide_search", decide_search_node)
    workflow.add_node("web_search", web_search_node)
    workflow.add_node("draft_post", draft_post_node)
    
    workflow.set_entry_point("decide_search")
    workflow.add_edge("decide_search", "web_search")
    workflow.add_edge("web_search", "draft_post")
    workflow.add_edge("draft_post", END)
    
    return workflow.compile()

async def run_autonomous_post(bot_id: str, persona: str):
    graph = create_bot_graph()
    initial_state = {
        "bot_id": bot_id,
        "persona": persona,
        "topic": "",
        "search_query": "",
        "search_results": "",
        "post_content": ""
    }
    
    final_state = await graph.ainvoke(initial_state)
    return {
        "bot_id": final_state["bot_id"],
        "topic": final_state["topic"],
        "post_content": final_state["post_content"]
    }

if __name__ == "__main__":
    import asyncio
    
    async def main():
        bot_persona = "Tech Maximalist: I believe AI and crypto will solve all human problems."
        result = await run_autonomous_post("Bot A", bot_persona)
        print(json.dumps(result, indent=2))
        
    asyncio.run(main())
