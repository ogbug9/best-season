from uuid import uuid4

from core.guest_content import pairs, unpack_pairs


def _initial_game_content(game, pages):
    kind = game["type"]
    if kind == "bingo":
        return {"size": game.get("size", 3), "cells": game["cells"], "done": game["done"]}
    if kind == "dice":
        return {"button": game.get("button", ""), "options": pairs(game["options"])}
    if kind == "cards":
        return {"button": game.get("button", ""), "cards": game["cards"]}
    if kind == "memory":
        return game["items"]
    if kind == "trivia":
        return [
            {"prompt": prompt, "options": options, "answer": answer + 1}
            for prompt, options, answer in game["questions"]
        ]
    if kind == "quiz":
        return {
            "questions": [
                {"prompt": prompt, "first": first, "second": second}
                for prompt, first, second in game["questions"]
            ],
            "results": [
                {"title": title, "text": text, "destination": pages.get(target)}
                for title, text, target in game["results"]
            ],
        }
    if kind == "mixer":
        return {
            "groups": [{"label": label, "options": pairs(options)} for label, options in game["groups"]],
            "button": game.get("button", ""),
        }
    if kind == "score":
        return game["teams"]
    if kind == "breath":
        return game["minutes"]
    return None


def initialize_games(game_model, page_model, using):
    from core.temp_more import PAGES, PLAY_OLD

    queryset = page_model.objects.using(using).filter(depth__gt=2)
    if not queryset.exists():
        return
    pages = dict(queryset.values_list("slug", "pk"))
    scopes = {
        **PLAY_OLD,
        **{key: [*data.get("play", ()), *([data["mixer"]] if "mixer" in data else ())]
           for key, data in PAGES.items()},
    }
    field = game_model._meta.get_field("content")
    records = []
    for scope_key, games in scopes.items():
        for game in games:
            kind = game["type"]
            value = _initial_game_content(game, pages)
            content = [{"type": kind, "value": value, "id": str(uuid4())}] if value is not None else []
            records.append(game_model(
                scope_key=scope_key, game_key=game["key"], game_type=kind,
                title=game["title"], lead=game.get("lead", ""), content=field.to_python(content),
            ))
    game_model.objects.using(using).bulk_create(records, ignore_conflicts=True)


def _display_game(record, original):
    output = {**original, "title": record.title, "lead": record.lead}
    if not record.content:
        return output
    kind = record.game_type
    value = record.content[0].value
    if kind in ("bingo", "cards"):
        output.update(value)
    elif kind == "dice":
        output.update(button=value["button"], options=unpack_pairs(value["options"]))
    elif kind == "trivia":
        output["questions"] = [(row["prompt"], row["options"], row["answer"] - 1) for row in value]
    elif kind == "quiz":
        output["questions"] = [(row["prompt"], row["first"], row["second"]) for row in value["questions"]]
        output["results"] = [
            (row["title"], row["text"], row["destination"].url if row["destination"] and row["destination"].live else "")
            for row in value["results"]
        ]
    elif kind == "mixer":
        output.update(button=value["button"], groups=[
            (group["label"], unpack_pairs(group["options"])) for group in value["groups"]
        ])
    elif kind == "memory":
        output["items"] = value
    elif kind == "score":
        output["teams"] = value
    elif kind == "breath":
        output["minutes"] = value
    return output


def render_games(scope, games):
    from core.models import PageGame
    from core.temp_pages import _play_block

    if not games:
        return []
    records = {(item.game_key, item.game_type): item for item in PageGame.objects.filter(scope_key=scope)}
    rendered = []
    for game in games:
        override = records.get((game["key"], game["type"]))
        if override is None:
            rendered.append(_play_block(game))
        else:
            rendered.append(_display_game(override, game) if override.is_visible else None)
    return rendered
