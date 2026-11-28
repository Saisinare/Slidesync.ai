"""Build the sample decks shown on the landing page (frontend/public/samples/*.pptx).

  python make_samples.py
"""
from pathlib import Path

from pptx import Presentation

OUT = Path(__file__).parent / "public" / "samples"

DECKS = {
    "pitch-deck.pptx": ("Lumen: energy bills, explained", [
        ("The problem", ["Households overpay 18% on energy", "Bills are confusing and arrive too late"],
         "Most families only see what they used a month after the fact, when it is too late to change anything."),
        ("Our solution", ["A smart plug app that shows cost per device, live", "Weekly nudges that save real money"],
         "Lumen turns every plug into a meter and tells you, in rupees, what each device is costing you right now."),
        ("Traction", ["12,000 homes in 6 months", "Average saving: 1,400 rupees a month", "4.8 star rating"],
         "We grew by word of mouth: twelve thousand homes in six months, saving fourteen hundred rupees a month on average."),
        ("The ask", ["Raising 1.5 million dollars seed", "Hardware partnerships and two new cities"],
         "We are raising a seed round of one and a half million dollars to expand to two more cities."),
    ]),
    "lecture.pptx": ("Newton's three laws of motion", [
        ("First law: inertia", ["Objects keep doing what they are doing", "Unless a force acts on them"],
         "A book on a table stays put, and a hockey puck keeps sliding, until a force changes that."),
        ("Second law: F = m a", ["Force equals mass times acceleration", "Heavier things need more force"],
         "Push an empty trolley and a full one with the same force: the empty one speeds up much faster."),
        ("Third law: action and reaction", ["Every force has an equal and opposite partner", "Rockets push gas down, and go up"],
         "When you jump, you push the Earth down a tiny bit, and the Earth pushes you up."),
        ("Quick recap", ["Which law explains seat belts?", "Which law explains a rocket launch?"],
         "Take a moment to answer these two questions before the next class."),
    ]),
    "quarterly-review.pptx": ("Q3 business review", [
        ("Headline numbers", ["Revenue up 24% year over year", "Operating margin 31%"],
         "It was our strongest quarter yet, with revenue up twenty four percent and margins above thirty percent."),
        ("What drove growth", ["Enterprise renewals at 96%", "Two new regions: Pune and Bengaluru"],
         "Renewals did the heavy lifting, and both new regions beat their targets in the first full quarter."),
        ("Risks", ["Hiring is behind plan by 8 roles", "Cloud costs grew faster than revenue"],
         "Two things need attention: we are eight hires behind, and cloud spend is growing too fast."),
        ("Q4 priorities", ["Close the hiring gap", "Cut cloud spend by 10%", "Launch the partner program"],
         "Next quarter we will close the hiring gap, cut cloud costs by ten percent and launch our partner program."),
    ]),
    "product-demo.pptx": ("Meet Tidy: your calendar, on autopilot", [
        ("Onboarding in 60 seconds", ["Connect Google or Outlook", "Tidy learns your focus hours"],
         "Getting started takes about a minute: connect your calendar and tell Tidy when you like to focus."),
        ("Smart scheduling", ["Finds the best slot for every meeting", "Protects deep-work blocks automatically"],
         "When someone books time with you, Tidy picks a slot that keeps your deep work intact."),
        ("Daily briefing", ["One email every morning", "Your day, travel time and prep notes"],
         "Each morning you get one short email with your day, travel time and anything to prepare."),
        ("Pricing", ["Free for personal use", "Teams: 6 dollars per person per month"],
         "Tidy is free for personal use, and six dollars a month per person for teams."),
    ]),
}


def build(name, title, slides):
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[0])
    s.shapes.title.text = title
    s.placeholders[1].text = "Sample deck · Slidesync.ai"
    s.notes_slide.notes_text_frame.text = f"Welcome. Today: {title}."
    for head, bullets, notes in slides:
        s = prs.slides.add_slide(prs.slide_layouts[1])
        s.shapes.title.text = head
        tf = s.placeholders[1].text_frame
        tf.text = bullets[0]
        for b in bullets[1:]:
            tf.add_paragraph().text = b
        s.notes_slide.notes_text_frame.text = notes
    OUT.mkdir(parents=True, exist_ok=True)
    prs.save(OUT / name)


for n, (t, sl) in DECKS.items():
    build(n, t, sl)
print("wrote", len(DECKS), "decks to", OUT)
