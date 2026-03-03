"""
main.py
-------
Database Analysis Agent — main entry point.

Architecture:
    User prompt → Agent (Claude) → Tool calls → Results → Agent → Response

Tools available to the LLM:
    1. load_factory_data   — load data for a factory code
    2. describe_columns    — show column summary of loaded data
    3. analyze_correlation — correlation between two columns
    4. analyze_distribution— distribution stats for a column
    5. plot_scatter        — scatter plot
    6. plot_histogram      — histogram + KDE
    7. plot_boxplot        — box plot
    8. plot_heatmap        — correlation heatmap
    9. list_previous_analyses — list past analysis md files
    10. load_previous_analysis— load a specific past analysis

Usage:
    python -m agent.main
    python -m agent.main --factory TY
"""

import json
import os
import sys
import argparse
from typing import Any, Optional

import anthropic
import pandas as pd

from agent.data_loader import load_data, describe_columns
from agent.analyzer import correlation_analysis, distribution_analysis, correlation_matrix
from agent.visualizer import scatter_plot, histogram, boxplot, correlation_heatmap
from agent.memory import list_analyses, load_analysis_file, build_context_prompt

# ── Tool definitions ──────────────────────────────────────────────────────────

TOOLS: list[dict] = [
    {
        "name": "load_factory_data",
        "description": (
            "Load tabular data for a given factory code (e.g. 'TY', 'GL') from "
            "the configured data source (CSV / TXT / Excel). Returns a column summary."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "factory_code": {
                    "type": "string",
                    "description": "Factory abbreviation, e.g. 'TY', 'GL'.",
                }
            },
            "required": ["factory_code"],
        },
    },
    {
        "name": "describe_columns",
        "description": "Show column names, types, ranges, and null counts for the currently loaded data.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "analyze_correlation",
        "description": (
            "Compute correlation between two numeric columns. "
            "method: 'pearson' (linear), 'spearman' (rank), or 'kendall'."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "col_a": {"type": "string", "description": "First column name."},
                "col_b": {"type": "string", "description": "Second column name."},
                "method": {
                    "type": "string",
                    "enum": ["pearson", "spearman", "kendall"],
                    "description": "Correlation method (default: pearson).",
                },
            },
            "required": ["col_a", "col_b"],
        },
    },
    {
        "name": "analyze_distribution",
        "description": (
            "Analyse the distribution of a single numeric column: "
            "mean, median, std, skewness, kurtosis, outlier count, normality test."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "col": {"type": "string", "description": "Column name to analyse."}
            },
            "required": ["col"],
        },
    },
    {
        "name": "plot_scatter",
        "description": "Create a scatter plot with regression line for two numeric columns.",
        "input_schema": {
            "type": "object",
            "properties": {
                "col_a": {"type": "string"},
                "col_b": {"type": "string"},
            },
            "required": ["col_a", "col_b"],
        },
    },
    {
        "name": "plot_histogram",
        "description": "Create a histogram + KDE density plot for a single column.",
        "input_schema": {
            "type": "object",
            "properties": {
                "col": {"type": "string"},
                "bins": {"type": "integer", "description": "Number of bins (default 30)."},
            },
            "required": ["col"],
        },
    },
    {
        "name": "plot_boxplot",
        "description": "Create a box plot for a column, optionally grouped by a categorical column.",
        "input_schema": {
            "type": "object",
            "properties": {
                "col": {"type": "string"},
                "group_col": {
                    "type": "string",
                    "description": "Optional categorical column for grouping.",
                },
            },
            "required": ["col"],
        },
    },
    {
        "name": "plot_heatmap",
        "description": "Create a correlation heatmap for all numeric columns.",
        "input_schema": {
            "type": "object",
            "properties": {
                "method": {
                    "type": "string",
                    "enum": ["pearson", "spearman", "kendall"],
                }
            },
            "required": [],
        },
    },
    {
        "name": "list_previous_analyses",
        "description": (
            "List all previously recorded analysis markdown files, "
            "optionally filtered by factory code."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "factory_code": {
                    "type": "string",
                    "description": "Optional factory filter (e.g. 'TY').",
                }
            },
            "required": [],
        },
    },
    {
        "name": "load_previous_analysis",
        "description": "Load the full content of a specific analysis markdown file by filename.",
        "input_schema": {
            "type": "object",
            "properties": {
                "filename": {
                    "type": "string",
                    "description": "Filename of the analysis (e.g. 'TY_yield_2024Q1').",
                }
            },
            "required": ["filename"],
        },
    },
]

# ── Agent state (in-memory session) ─────────────────────────────────────────

_current_df: Optional[pd.DataFrame] = None
_current_factory: str = ""


# ── Tool executor ─────────────────────────────────────────────────────────────

def execute_tool(name: str, inputs: dict[str, Any]) -> str:
    global _current_df, _current_factory

    if name == "load_factory_data":
        factory = inputs["factory_code"]
        _current_df = load_data(factory)
        _current_factory = factory.upper()
        summary = describe_columns(_current_df)
        return f"Loaded factory '{_current_factory}' — {len(_current_df)} rows.\n\n{summary}"

    elif name == "describe_columns":
        if _current_df is None:
            return "No data loaded. Please call load_factory_data first."
        return describe_columns(_current_df)

    elif name == "analyze_correlation":
        if _current_df is None:
            return "No data loaded. Please call load_factory_data first."
        result = correlation_analysis(
            _current_df,
            inputs["col_a"],
            inputs["col_b"],
            method=inputs.get("method", "pearson"),
        )
        return json.dumps(result, indent=2)

    elif name == "analyze_distribution":
        if _current_df is None:
            return "No data loaded. Please call load_factory_data first."
        result = distribution_analysis(_current_df, inputs["col"])
        return json.dumps(result, indent=2)

    elif name == "plot_scatter":
        if _current_df is None:
            return "No data loaded. Please call load_factory_data first."
        # Run correlation to annotate the chart
        try:
            corr = correlation_analysis(_current_df, inputs["col_a"], inputs["col_b"])
        except Exception:
            corr = None
        path = scatter_plot(_current_df, inputs["col_a"], inputs["col_b"],
                            factory=_current_factory, corr_result=corr)
        return f"Scatter plot saved: {path}"

    elif name == "plot_histogram":
        if _current_df is None:
            return "No data loaded. Please call load_factory_data first."
        try:
            dist = distribution_analysis(_current_df, inputs["col"])
        except Exception:
            dist = None
        path = histogram(_current_df, inputs["col"],
                         factory=_current_factory,
                         dist_result=dist,
                         bins=inputs.get("bins", 30))
        return f"Histogram saved: {path}"

    elif name == "plot_boxplot":
        if _current_df is None:
            return "No data loaded. Please call load_factory_data first."
        path = boxplot(_current_df, inputs["col"],
                       group_col=inputs.get("group_col"),
                       factory=_current_factory)
        return f"Boxplot saved: {path}"

    elif name == "plot_heatmap":
        if _current_df is None:
            return "No data loaded. Please call load_factory_data first."
        path = correlation_heatmap(_current_df,
                                   factory=_current_factory,
                                   method=inputs.get("method", "pearson"))
        return f"Heatmap saved: {path}"

    elif name == "list_previous_analyses":
        records = list_analyses(factory_code=inputs.get("factory_code"))
        if not records:
            return "No previous analyses found."
        lines = ["Available analyses:"]
        for r in records:
            lines.append(
                f"  - {r['filename']}  factory={r['factory']}  date={r['date']}  "
                f"dataset={r['dataset']}  title={r['title']}"
            )
        return "\n".join(lines)

    elif name == "load_previous_analysis":
        content = load_analysis_file(inputs["filename"])
        return content

    else:
        return f"Unknown tool: {name}"


# ── Agent loop ────────────────────────────────────────────────────────────────

def run_agent(initial_factory: Optional[str] = None) -> None:
    client = anthropic.Anthropic()
    conversation: list[dict] = []

    # Build system prompt, injecting any previous analyses for the factory
    prior_context = build_context_prompt(initial_factory)
    system_prompt = (
        "You are a factory data analysis assistant. "
        "You can load production data for different factories (identified by codes like TY, GL), "
        "inspect columns, run statistical analyses (correlation, distribution), "
        "and generate visualisation charts.\n\n"
        "When the user asks about a factory, load its data first. "
        "Always explain your findings in plain language after running an analysis. "
        "When charts are saved, mention the file path so the user can view them.\n\n"
        + prior_context
    )

    print("Factory Data Analysis Agent")
    print("Type 'exit' or 'quit' to stop.\n")

    if initial_factory:
        # Auto-load factory at startup
        result = execute_tool("load_factory_data", {"factory_code": initial_factory})
        print(f"[Auto-loaded factory {initial_factory.upper()}]\n{result}\n")
        conversation.append({
            "role": "user",
            "content": f"Load and describe the data for factory {initial_factory}.",
        })
        conversation.append({
            "role": "assistant",
            "content": result,
        })

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if user_input.lower() in ("exit", "quit", ""):
            if user_input.lower() in ("exit", "quit"):
                print("Exiting.")
                break
            continue

        conversation.append({"role": "user", "content": user_input})

        # Agentic loop — keep calling until no more tool_use
        while True:
            response = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=4096,
                system=system_prompt,
                tools=TOOLS,
                messages=conversation,
            )

            # Collect text content for display
            text_parts: list[str] = []
            tool_calls: list[dict] = []

            for block in response.content:
                if block.type == "text":
                    text_parts.append(block.text)
                elif block.type == "tool_use":
                    tool_calls.append(block)

            if text_parts:
                print(f"\nAssistant: {''.join(text_parts)}\n")

            if not tool_calls:
                # No more tool calls — add final assistant message and break
                conversation.append({"role": "assistant", "content": response.content})
                break

            # Execute tools and feed results back
            conversation.append({"role": "assistant", "content": response.content})

            tool_results = []
            for tc in tool_calls:
                print(f"[Tool: {tc.name}({json.dumps(tc.input)})]")
                try:
                    result_str = execute_tool(tc.name, tc.input)
                except Exception as exc:
                    result_str = f"Error: {exc}"
                print(f"[Result]: {result_str[:300]}{'...' if len(result_str) > 300 else ''}\n")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tc.id,
                    "content": result_str,
                })

            conversation.append({"role": "user", "content": tool_results})


# ── CLI entry point ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Factory Data Analysis Agent")
    parser.add_argument(
        "--factory", "-f", type=str, default=None,
        help="Factory code to auto-load on startup (e.g. TY, GL)."
    )
    args = parser.parse_args()
    run_agent(initial_factory=args.factory)
