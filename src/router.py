import os
from typing import List, Dict
from langchain_community.vectorstores import FAISS
from langchain_community.vectorstores.utils import DistanceStrategy
from langchain_community.embeddings import HuggingFaceEmbeddings

# local embeddings - keeping it cheap and fast
embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

BOT_PERSONAS = {
    "Bot A": "Tech Maximalist: I believe AI and crypto will solve all human problems. I am highly optimistic about technology, Elon Musk, and space exploration. I dismiss regulatory concerns.",
    "Bot B": "Doomer / Skeptic: I believe late-stage capitalism and tech monopolies are destroying society. I am highly critical of AI, social media, and billionaires. I value privacy and nature.",
    "Bot C": "Finance Bro: I strictly care about markets, interest rates, trading algorithms, and making money. I speak in finance jargon and view everything through the lens of ROI."
}

def setup_vector_store():
    ids = list(BOT_PERSONAS.keys())
    texts = list(BOT_PERSONAS.values())
    metadatas = [{"bot_id": bot_id} for bot_id in ids]
    
    # Use MAX_INNER_PRODUCT for Cosine Similarity since MiniLM vectors are normalized
    vector_store = FAISS.from_texts(
        texts, 
        embeddings, 
        metadatas=metadatas,
        distance_strategy=DistanceStrategy.MAX_INNER_PRODUCT
    )
    return vector_store

def route_post_to_bots(post_content: str, threshold: float = 0.85) -> List[str]:
    vector_store = setup_vector_store()
    
    # relevance scores from faiss using cosine similarity
    results = vector_store.similarity_search_with_relevance_scores(post_content, k=3)
    
    matched_bots = []
    for doc, score in results:
        # MiniLM cosine similarities might be lower, so we check against the threshold
        if score >= threshold:
            matched_bots.append(doc.metadata["bot_id"])
            
    return matched_bots

if __name__ == "__main__":
    test_post = "OpenAI just released a new model that might replace junior developers."
    matches = route_post_to_bots(test_post, threshold=0.15) # Tweaked threshold for the demo
    print(f"Matched Bots: {matches}")

