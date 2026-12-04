"""Simple lexical retrieval baseline."""

import re
from unittest.mock import patch

from developer_toolkit.context.candidate_selector import (
    select_candidates,
)
from developer_toolkit.context.task_analyzer import (
    analyze_task,
    split_identifier,
)


def keyword_score(symbol, file, analysis):
    """Score symbols by simple keyword overlap."""

    text = " ".join(
        [
            symbol["name"],
            symbol["qualified_name"],
            file,
        ]
    )

    words = set(re.findall(r"\w+", text.casefold()))

    words.update(part.casefold() for part in split_identifier(symbol["qualified_name"]))

    matches = sorted(set(analysis.keywords) & words)

    return len(matches), [f"keyword:{word}" for word in matches]


def select_keyword_candidates(
    config,
    task,
    limit=50,
):
    analysis = analyze_task(task)

    with patch(
        "developer_toolkit.context.candidate_selector.score_candidate",
        side_effect=keyword_score,
    ):
        return select_candidates(
            config,
            analysis,
            limit=limit,
        )
