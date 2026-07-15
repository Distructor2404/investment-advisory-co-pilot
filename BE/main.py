import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()

from logging_config import configure_logging

configure_logging()

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse
from langchain_core.messages import AIMessage, AIMessageChunk

from config import settings
from db.checkpointer import get_checkpointer
from db.chat_store import ChatStore
from db.eval_store import EvalStore
from db.portfolio_db import init_portfolios
from eval_runner import run_evaluation, run_one_case
from graph.workflow import build_llm
from graph.workflow import create_graph
from schemas.models import (
    ChatRequest,
    HealthResponse,
    ThreadOut,
    MessageOut,
    EvalRunResponse,
)
from tools.portfolio_tools import _valid_client_ids

logger = logging.getLogger("app")

graph = None
checkpointer = None
chat_store: ChatStore | None = None
eval_store: EvalStore | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global graph, checkpointer, chat_store, eval_store
    logger.info("startup.begin", extra={"event": "startup"})

    t0 = time.perf_counter()
    init_portfolios(settings.DATABASE_URL)
    logger.info("startup.portfolios_ready", extra={"event": "startup"})

    checkpointer = get_checkpointer(settings.DATABASE_URL)
    logger.info("startup.checkpointer_ready", extra={"event": "startup"})

    chat_store = ChatStore(settings.DATABASE_URL)
    logger.info("startup.chat_store_ready", extra={"event": "startup"})

    eval_store = EvalStore(settings.DATABASE_URL)
    logger.info("startup.eval_store_ready", extra={"event": "startup"})

    graph = create_graph(checkpointer)
    logger.info(
        "startup.complete",
        extra={"event": "startup", "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)},
    )
    yield

    if chat_store:
        chat_store.close()
    if eval_store:
        eval_store.close()
    if checkpointer and hasattr(checkpointer, "conn"):
        try:
            checkpointer.conn.close()
        except Exception:
            logger.warning("shutdown.checkpointer_close_failed", exc_info=True)
    logger.info("shutdown.complete", extra={"event": "shutdown"})


app = FastAPI(
    title="XYZ Capital Investment Advisory Co-Pilot",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Log every HTTP request with a correlation id, path, status, and latency."""
    request_id = str(uuid.uuid4())
    start = time.perf_counter()
    logger.info(
        "request.start",
        extra={
            "event": "request",
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
        },
    )
    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            "request.error",
            extra={
                "event": "request",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "elapsed_ms": round((time.perf_counter() - start) * 1000, 1),
            },
        )
        raise

    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request.end",
        extra={
            "event": "request",
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "elapsed_ms": round((time.perf_counter() - start) * 1000, 1),
        },
    )
    return response


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(status="ok", service="investment-advisory-copilot")


# ── Evaluation / Testing ─────────────────────────────────────


EVAL_CONCURRENCY = 5


@app.post("/api/eval/run", response_model=EvalRunResponse)
async def run_eval():
    """Run all stored evaluation cases against the agent, judge each response,
    persist the results, and return a pass/fail summary with pass percentage."""
    if graph is None or eval_store is None:
        raise HTTPException(status_code=503, detail="Service not ready")

    import anyio

    # Run the (blocking) evaluation loop in a worker thread so we don't block the loop.
    summary = await anyio.to_thread.run_sync(run_evaluation, graph, eval_store)
    return summary


@app.post("/api/eval/stream")
async def stream_eval():
    """Run the evaluation suite as a live job: streams the full case list first, then
    each result as it completes (with up to 5 cases running concurrently), then a final
    summary. Server-Sent Events."""
    if graph is None or eval_store is None:
        raise HTTPException(status_code=503, detail="Service not ready")

    import asyncio
    import anyio

    run_id = str(uuid.uuid4())
    cases = eval_store.get_cases()
    judge_llm = build_llm(streaming=False)

    async def event_generator():
        # 1) Announce all cases up-front so the UI can render them as "pending".
        yield {
            "event": "message",
            "data": json.dumps(
                {
                    "type": "cases",
                    "run_id": run_id,
                    "total": len(cases),
                    "concurrency": EVAL_CONCURRENCY,
                    "cases": [
                        {
                            "case_id": c["id"],
                            "client_id": c["client_id"],
                            "category": c["category"],
                            "query": c["query"],
                            "expected_answer": c["expected_answer"],
                        }
                        for c in cases
                    ],
                }
            ),
        }

        logger.info(
            "eval.stream_start",
            extra={"event": "eval", "run_id": run_id, "total": len(cases), "concurrency": EVAL_CONCURRENCY},
        )

        sem = asyncio.Semaphore(EVAL_CONCURRENCY)
        queue: asyncio.Queue = asyncio.Queue()

        async def worker(case):
            async with sem:
                result = await anyio.to_thread.run_sync(run_one_case, graph, judge_llm, case)
            await queue.put(result)

        tasks = [asyncio.create_task(worker(c)) for c in cases]

        completed = 0
        passed = 0
        t0 = time.perf_counter()
        try:
            while completed < len(cases):
                result = await queue.get()
                completed += 1
                if result["passed"]:
                    passed += 1

                # Persist as each case finishes.
                eval_store.save_result(
                    run_id=run_id,
                    case_id=result["case_id"],
                    client_id=result["client_id"],
                    query=result["query"],
                    expected_answer=result["expected_answer"],
                    actual_answer=result["actual_answer"],
                    passed=result["passed"],
                    reason=result["reason"],
                )

                logger.info(
                    "eval.case_done",
                    extra={
                        "event": "eval",
                        "run_id": run_id,
                        "case_id": result["case_id"],
                        "passed": result["passed"],
                        "progress": f"{completed}/{len(cases)}",
                    },
                )

                yield {
                    "event": "message",
                    "data": json.dumps(
                        {
                            "type": "result",
                            "result": result,
                            "progress": {
                                "completed": completed,
                                "total": len(cases),
                                "passed": passed,
                                "failed": completed - passed,
                            },
                        }
                    ),
                }

            await asyncio.gather(*tasks)

            total = len(cases)
            pass_pct = round(passed / total * 100, 1) if total else 0.0
            summary = {
                "type": "summary",
                "run_id": run_id,
                "total": total,
                "passed": passed,
                "failed": total - passed,
                "pass_pct": pass_pct,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
            logger.info("eval.stream_complete", extra={"event": "eval", **{k: summary[k] for k in ("run_id", "total", "passed", "pass_pct")}})
            yield {"event": "message", "data": json.dumps(summary)}
            yield {"event": "message", "data": "[DONE]"}
        except Exception as e:
            logger.exception("eval.stream_error", extra={"event": "eval", "run_id": run_id})
            for t in tasks:
                t.cancel()
            yield {"event": "message", "data": json.dumps({"type": "error", "error": str(e)})}

    return EventSourceResponse(event_generator())


# ── Thread & Message History ─────────────────────────────────


@app.get("/api/threads/{client_id}", response_model=list[ThreadOut])
async def list_threads(client_id: str):
    if chat_store is None:
        raise HTTPException(503, "Service not ready")
    return chat_store.get_threads(client_id)


@app.get("/api/messages/{thread_id}", response_model=list[MessageOut])
async def list_messages(thread_id: str):
    if chat_store is None:
        raise HTTPException(503, "Service not ready")
    return chat_store.get_messages(thread_id)


@app.delete("/api/threads/{thread_id}")
async def delete_thread(thread_id: str, client_id: str):
    if chat_store is None:
        raise HTTPException(503, "Service not ready")
    deleted = chat_store.delete_thread(thread_id, client_id)
    if not deleted:
        raise HTTPException(404, "Thread not found")
    logger.info(
        "thread.deleted",
        extra={"event": "thread", "thread_id": thread_id, "client_id": client_id},
    )
    return {"status": "deleted"}


# ── Chat (SSE Streaming) ────────────────────────────────────


def _extract_text(content) -> str | None:
    if isinstance(content, str) and content:
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str) and block:
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text" and block.get("text"):
                parts.append(block["text"])
        return "".join(parts) if parts else None
    return None


@app.post("/api/chat")
async def chat(request: ChatRequest):
    if graph is None or chat_store is None:
        raise HTTPException(status_code=503, detail="Service not ready")

    valid_ids = _valid_client_ids()
    if request.client_id not in valid_ids:
        logger.warning(
            "chat.invalid_client",
            extra={"event": "chat", "client_id": request.client_id},
        )
        raise HTTPException(
            status_code=404,
            detail=f"Client {request.client_id} not found. Valid clients: {sorted(valid_ids)}",
        )

    thread_id = f"{request.client_id}_{request.thread_id}"
    log_ctx = {
        "event": "chat",
        "client_id": request.client_id,
        "thread_id": thread_id,
        "message_len": len(request.message),
    }
    logger.info("chat.received", extra=log_ctx)

    # Ensure thread exists; use first message as title
    title = request.message[:80] + ("…" if len(request.message) > 80 else "")
    chat_store.ensure_thread(thread_id, request.client_id, title)
    chat_store.update_thread_title(thread_id, title)

    # Save user message
    chat_store.add_message(thread_id, "user", request.message)

    input_state = {
        "messages": [{"role": "user", "content": request.message}],
        "client_id": request.client_id,
    }

    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 25}

    async def event_generator():
        full_response = []
        agents_used = []
        t0 = time.perf_counter()
        specialists = ("portfolio", "market", "securities", "risk", "performance")
        try:
            # Multi-mode stream: "updates" gives per-node state changes (for live agent
            # status), "messages" gives token chunks (for the synthesized answer).
            for mode, chunk in graph.stream(
                input_state,
                config=config,
                stream_mode=["updates", "messages"],
            ):
                if mode == "updates":
                    for node, update in (chunk or {}).items():
                        if node == "supervisor":
                            nxt = update.get("next") if isinstance(update, dict) else None
                            if nxt and nxt in specialists:
                                yield {
                                    "event": "message",
                                    "data": json.dumps({"status": "working", "agent": nxt}),
                                }
                            elif nxt == "FINISH":
                                yield {
                                    "event": "message",
                                    "data": json.dumps({"status": "synthesizing"}),
                                }
                        elif node in specialists:
                            if node not in agents_used:
                                agents_used.append(node)
                                logger.info("chat.agent_used", extra={**log_ctx, "agent": node})
                            yield {
                                "event": "message",
                                "data": json.dumps({"status": "done", "agent": node}),
                            }
                    continue

                # mode == "messages"
                msg, metadata = chunk
                node = metadata.get("langgraph_node") if isinstance(metadata, dict) else None

                if not isinstance(msg, (AIMessage, AIMessageChunk)):
                    continue

                # Only stream the final synthesized answer to the user.
                if node != "synthesize":
                    continue

                text = _extract_text(msg.content)
                if text:
                    full_response.append(text)
                    yield {
                        "event": "message",
                        "data": json.dumps({"content": text}),
                    }

            # Save assistant response to DB
            assistant_text = "".join(full_response)
            if assistant_text:
                chat_store.add_message(thread_id, "assistant", assistant_text)

            logger.info(
                "chat.completed",
                extra={
                    **log_ctx,
                    "agents_used": agents_used,
                    "response_len": len(assistant_text),
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                },
            )
            yield {"event": "message", "data": "[DONE]"}
        except Exception as e:
            logger.exception(
                "chat.error",
                extra={
                    **log_ctx,
                    "agents_used": agents_used,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                },
            )
            # Save error as assistant message so history shows it
            chat_store.add_message(thread_id, "assistant", f"Error: {e}")
            yield {
                "event": "error",
                "data": json.dumps({"error": str(e)}),
            }

    return EventSourceResponse(event_generator())


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
