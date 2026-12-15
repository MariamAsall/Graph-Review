import os
import sys

sys.path.insert(0, "src")
os.environ.setdefault("QDRANT_URL", "qdrant_local")

import gradio as gr
import spaces

from graph_review import graph_loader, vectors
from graph_review.api import CASES, ReviewRequest, review
from graph_review.api import app as api_app
from graph_review.llm import Review

# Fill Neo4j Aura and the embedded Qdrant once, when the Space starts.
graph_loader.main()
vectors.main()


# ZeroGPU Spaces must declare at least one GPU function. We don't need a GPU
# (embeddings run on CPU, the LLM runs on Groq), so this one is never called.
@spaces.GPU
def gpu_placeholder():
    return None


def run_review(case_id, use_graph, use_vectors):
    result = review(ReviewRequest(case_id=case_id, use_graph=use_graph, use_vectors=use_vectors))
    if isinstance(result, dict):
        result = Review(**result)
    rows = [[f.function, f.severity, f.problem] for f in result.findings]
    case = CASES[case_id]
    diff = f"{case['file']}\n- {case['old']}\n+ {case['new']}"
    return diff, rows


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
    demo.launch(prevent_thread_lock=True)
    # Our FastAPI app lives under /v1: /v1/docs, /v1/cases, /v1/review, /v1/graph.
    demo.app.mount("/v1", api_app)
    demo.block_thread()
