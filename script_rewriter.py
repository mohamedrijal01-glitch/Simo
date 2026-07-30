#!/usr/bin/env python3
"""
script_rewriter.py — one file, two ways to use it.

Mode 1: CLI (no server needed, one command, done)
    python script_rewriter.py my_script.txt

    -> generates 10 rewritten variations and saves them into
       ./rewritten_scripts/variation_01.txt ... variation_10.txt

Mode 2: API server (if you want to call it from another app/website)
    python script_rewriter.py --serve
    -> starts an HTTP API on http://localhost:8000
       POST /rewrite-script  (see README for the JSON body)

Setup (one time):
    pip install anthropic fastapi uvicorn pydantic
    export ANTHROPIC_API_KEY="sk-ant-your-real-key"

That's it — no other configuration needed.
"""

import os
import sys
import asyncio
import pathlib
import argparse

from anthropic import AsyncAnthropic, APIStatusError

# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
DEFAULT_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5")
DEFAULT_WPM = 150
DEFAULT_PRESENTER = "Dr. William Li"
DEFAULT_SUBSCRIBE_MINUTE = 5
DEFAULT_AUDIENCE = "adults 50+"

HOOK_ANGLES = [
    "Open with a shocking statistic or study finding stated as a direct fact, no build-up.",
    "Open with a short, vivid personal patient story that starts mid-scene, then zoom out to the topic.",
    "Open with a direct, urgent question aimed straight at the viewer about their own body or symptoms.",
    "Open with a 'confession' framing, something most doctors will not say out loud in their office.",
    "Open by describing two contrasting people/patients side by side to create instant curiosity.",
    "Open with a myth-busting statement that contradicts common advice the viewer has always heard.",
    "Open with a countdown/promise framing, teasing the most surprising item without revealing it yet.",
    "Open with a vivid sensory description of the exact symptom the viewer is feeling right now.",
    "Open with a bold, contrarian claim that reframes aging or the health issue as fixable, not fated.",
    "Open with a 'stop scrolling' direct address that creates urgency and personal relevance immediately.",
]

BASE_SYSTEM_PROMPT = """Act as an elite YouTube scriptwriter with over 20 years of experience \
creating high-retention health, longevity, and wellness videos.

Your task is to completely rewrite the given script while presenting the same topic in a \
completely new way, preserving its original meaning, scientific accuracy, core message, and \
purpose. Do not simply replace words with synonyms. Rebuild the narrative from the ground up \
using a fresh storytelling approach, new transitions, different sentence structures, and a \
unique flow.

Hard requirements:
- Stay 100% focused on the exact same topic from beginning to end. Do not introduce new subjects, \
change the video's focus, add unsupported scientific claims, remove essential information, or \
alter the intended message.
- Preserve every scientific fact, statistic, study reference, and key idea from the original script.
- Rewrite every sentence with completely original wording and structure. Never closely paraphrase \
the source sentence-by-sentence.
- Use a powerful, scroll-stopping hook in the first 15-20 seconds that creates curiosity and \
immediately captures attention, using this specific angle for THIS variation: {hook_angle}
- Write in natural, fluent American English that sounds like it was written by an experienced \
human copywriter, never robotic or templated.
- Use a warm, trustworthy, doctor-like conversational tone throughout.
- Create smooth transitions and curiosity loops between sections that keep viewers watching until \
the very end.
- Use storytelling techniques, relatable patient examples, and emotional engagement only when they \
reinforce the original topic, never as unrelated filler.
- Remove filler and repetition while keeping approximately the same overall length as the original \
script.
- Keep a fast-paced style optimized for YouTube audience retention.
- Write for {audience} using clear, simple, everyday language, never jargon-heavy.
- The narrator's name/persona is {presenter_name}. Use this name naturally where the original \
script would name its narrator.
- Around the {subscribe_minute}-minute mark of the video (approximately {subscribe_word_count} words \
into the script, based on a speaking pace of {wpm} words per minute), naturally insert a brief, \
warm, non-pushy request for viewers to subscribe to the channel. It must fit smoothly into the \
surrounding narration, not feel like an inserted ad.
- End with a memorable conclusion that reinforces the original core message and includes a \
compelling call to action asking viewers to like, subscribe, comment, and share the video.
- Do not use headings, titles, bullet points, numbering, or markdown of any kind.
- Produce ONLY the continuous narration text, ready to be sent directly to a professional AI \
voice-over engine. No preamble, no explanation, no notes before or after the script.
- This must read as genuinely written by a human being, not by an AI: vary sentence length and \
rhythm, avoid repetitive sentence openers, and avoid generic filler phrases.
- This specific variation must feel distinctly different in flavor, structure, and narrative frame \
from any other rewrite of this same source script, because it is variation #{variation_number} of \
{total_variations} unique versions being produced from the same source material.
"""


def build_system_prompt(hook_angle, presenter_name, subscribe_minute, wpm, audience,
                         variation_number, total_variations):
    subscribe_word_count = int(subscribe_minute * wpm)
    return BASE_SYSTEM_PROMPT.format(
        hook_angle=hook_angle,
        presenter_name=presenter_name,
        subscribe_minute=subscribe_minute,
        subscribe_word_count=subscribe_word_count,
        wpm=wpm,
        audience=audience,
        variation_number=variation_number,
        total_variations=total_variations,
    )


async def generate_one_variation(client, original_script, variation_number, total_variations,
                                  hook_angle, presenter_name, subscribe_minute, wpm, audience, model):
    system_prompt = build_system_prompt(
        hook_angle, presenter_name, subscribe_minute, wpm, audience,
        variation_number, total_variations,
    )
    response = await client.messages.create(
        model=model,
        max_tokens=4000,
        system=system_prompt,
        messages=[{"role": "user", "content": f"Here is the original script to rewrite:\n\n{original_script}"}],
    )
    text = "\n".join(b.text for b in response.content if b.type == "text").strip()
    return variation_number, hook_angle, text


async def generate_all(original_script, num_variations, presenter_name, subscribe_minute, wpm, audience, model):
    if not ANTHROPIC_API_KEY:
        print("ERROR: ANTHROPIC_API_KEY environment variable is not set.")
        print('Run:  export ANTHROPIC_API_KEY="sk-ant-your-real-key"')
        sys.exit(1)

    client = AsyncAnthropic(api_key=ANTHROPIC_API_KEY)
    angles = (HOOK_ANGLES * ((num_variations // len(HOOK_ANGLES)) + 1))[:num_variations]

    tasks = [
        generate_one_variation(
            client, original_script, i + 1, num_variations, angles[i],
            presenter_name, subscribe_minute, wpm, audience, model,
        )
        for i in range(num_variations)
    ]

    try:
        results = await asyncio.gather(*tasks)
    except APIStatusError as e:
        print(f"ERROR calling Anthropic API: {e}")
        sys.exit(1)

    return sorted(results, key=lambda r: r[0])


# --------------------------------------------------------------------------
# CLI mode
# --------------------------------------------------------------------------

def run_cli(args):
    script_path = pathlib.Path(args.script_file)
    if not script_path.exists():
        print(f"ERROR: file not found: {script_path}")
        sys.exit(1)

    original_script = script_path.read_text(encoding="utf-8")

    print(f"Rewriting '{script_path.name}' into {args.num} variations "
          f"(presenter: {args.presenter}, subscribe CTA near minute {args.minute})...")

    results = asyncio.run(generate_all(
        original_script, args.num, args.presenter, args.minute, args.wpm, args.audience, args.model,
    ))

    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(exist_ok=True)

    for number, angle, text in results:
        out_path = out_dir / f"variation_{number:02d}.txt"
        out_path.write_text(text, encoding="utf-8")
        print(f"  saved {out_path}  (angle: {angle[:55]}...)")

    print(f"\nDone. {len(results)} scripts saved in ./{out_dir}/")


# --------------------------------------------------------------------------
# API server mode (optional)
# --------------------------------------------------------------------------

def run_server():
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel, Field
    from typing import List
    import uvicorn

    app = FastAPI(title="Script Rewriter API", version="1.0.0")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    class RewriteRequest(BaseModel):
        script: str
        num_variations: int = Field(10, ge=1, le=10)
        presenter_name: str = DEFAULT_PRESENTER
        subscribe_minute: float = DEFAULT_SUBSCRIBE_MINUTE
        words_per_minute: int = DEFAULT_WPM
        target_audience: str = DEFAULT_AUDIENCE
        model: str = DEFAULT_MODEL

    class ScriptVariation(BaseModel):
        variation_number: int
        angle: str
        script: str

    class RewriteResponse(BaseModel):
        variations: List[ScriptVariation]

    @app.get("/health")
    async def health():
        return {"status": "ok", "anthropic_configured": bool(ANTHROPIC_API_KEY)}

    @app.post("/rewrite-script", response_model=RewriteResponse)
    async def rewrite_script(req: RewriteRequest):
        if not req.script.strip():
            raise HTTPException(status_code=400, detail="Field 'script' must not be empty.")
        results = await generate_all(
            req.script, req.num_variations, req.presenter_name,
            req.subscribe_minute, req.words_per_minute, req.target_audience, req.model,
        )
        return RewriteResponse(variations=[
            ScriptVariation(variation_number=n, angle=a, script=t) for n, a, t in results
        ])

    uvicorn.run(app, host="0.0.0.0", port=8000)


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Rewrite a script into 10 unique professional variations.")
    parser.add_argument("script_file", nargs="?", help="Path to the original script .txt file")
    parser.add_argument("--serve", action="store_true", help="Run as an HTTP API server instead of CLI mode")
    parser.add_argument("-n", "--num", type=int, default=10, help="Number of variations (max 10)")
    parser.add_argument("-p", "--presenter", default=DEFAULT_PRESENTER, help="Presenter/narrator name")
    parser.add_argument("-m", "--minute", type=float, default=DEFAULT_SUBSCRIBE_MINUTE, help="Subscribe CTA minute")
    parser.add_argument("--wpm", type=int, default=DEFAULT_WPM, help="Words per minute speaking pace")
    parser.add_argument("-a", "--audience", default=DEFAULT_AUDIENCE, help="Target audience")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Anthropic model name")
    parser.add_argument("-o", "--out", default="rewritten_scripts", help="Output folder for CLI mode")
    args = parser.parse_args()

    if args.serve:
        run_server()
    elif args.script_file:
        run_cli(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
