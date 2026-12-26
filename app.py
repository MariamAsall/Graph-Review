import os
import sys

sys.path.insert(0, "src")
os.environ.setdefault("QDRANT_URL", "qdrant_local")
os.environ.setdefault("GRAPH_FALLBACK", "1")

import gradio as gr
import spaces

from graph_review import graph_loader, graph_store, vectors
from graph_review.api import CASES, ReviewRequest, review
from graph_review.api import app as api_app
from graph_review.llm import Review

# Fill Neo4j Aura and the embedded Qdrant once, when the Space starts.
# If the free Neo4j database is paused or gone, the demo still starts.
try:
    graph_loader.main()
except Exception as error:
    graph_store.use_memory(error)
vectors.main()


# ZeroGPU Spaces must declare at least one GPU function. We don't need a GPU
# (embeddings run on CPU, the LLM runs on Groq), so this one is never called.
@spaces.GPU
def gpu_placeholder():
    return None


# The demo cases never change, so each answer is cached: repeat visitors
# don't spend the free Groq quota (100 requests per day).
CACHE = {}


def run_review(case_id, use_graph, use_vectors):
    case = CASES[case_id]
    diff = f"{case['file']}\n- {case['old']}\n+ {case['new']}"
    key = (case_id, use_graph, use_vectors)
    if key not in CACHE:
        try:
            result = review(ReviewRequest(case_id=case_id, use_graph=use_graph, use_vectors=use_vectors))
        except Exception as error:
            if "rate_limit" in str(error) or "429" in str(error):
                raise gr.Error("The free LLM quota is used up for now. Please try again later.")
            raise gr.Error(f"Review failed: {type(error).__name__}")
        if isinstance(result, dict):
            result = Review(**result)
        CACHE[key] = [[f.function, f.severity, f.problem] for f in result.findings]
    return diff, CACHE[key]


with gr.Blocks(title="GraphReview") as demo:
    gr.Markdown(
        "# GraphReview\n"
        "GraphRAG code review: who else breaks when this changes? "
        "Pick a planted bug and let the agents review it. "
        "The REST API is at [/v1/docs](/v1/docs)."
    )
    with gr.Row():
        case = gr.Dropdown(list(CASES), value=list(CASES)[0], label="Planted change")
        use_graph = gr.Checkbox(True, label="Graph context (Neo4j)")
        use_vectors = gr.Checkbox(True, label="Similar code (Qdrant)")
    button = gr.Button("Review this change", variant="primary")
    diff = gr.Code(label="Change", language=None)
    findings = gr.Dataframe(headers=["function", "severity", "problem"], label="Findings", wrap=True)
    button.click(run_review, [case, use_graph, use_vectors], [diff, findings])

if __name__ == "__main__":
    # Gradio owns port 7860 (ZeroGPU checks for @spaces.GPU inside launch()).
    demo.launch(prevent_thread_lock=True, ssr_mode=False)
    # Our FastAPI app lives under /v1: /v1/docs, /v1/cases, /v1/review, /v1/graph.
    demo.app.mount("/v1", api_app)
    demo.block_thread()