"""Generate the synthetic Pulse sample materials (dev-only; outputs are committed).

    python slidestudio/fixtures/make_pulse.py

Screenshots come from make_screens.mjs. Everything here is invented demo data.
"""
from pathlib import Path

OUT = Path(__file__).parent / 'pulse'
MONTHS = ['ינואר', 'פברואר', 'מרץ', 'אפריל', 'מאי', 'יוני']
RATES = [18, 21, 23, 28, 38, 43]
ACCESS = 1200

NOTES = """# Pulse: חצי שנה ראשונה

קהל: צוות ההנהלה, ישיבת רבעון
מטרה: להחליט אם להרחיב את Pulse לכל החברה

## מה קרה
- ינואר: פתחנו את Pulse לכל העובדים עם גישה.
- מרץ: תיקנו את הכניסה עם חשבון החברה.
- מאי: נוסף מסך התחלה למשתמשים חדשים (start-screen-may.png). לפני כן הם נחתו במסך הבית (home-april.png).
- המסך החדש הכפיל את השימוש.
- NPS עלה ל־62 לפי הסקר האחרון.

## הצעדים הבאים
- לבדוק אם משתמשים חדשים חוזרים בשבוע השני
- להשוות בין צוותים שקיבלו הדרכה לצוותים שלא
- להחליט ביולי אם להרחיב לכל החברה
"""


def main():
    from openpyxl import Workbook
    from pptx import Presentation
    from PIL import Image, ImageDraw, JpegImagePlugin  # noqa: F401 - the PDF writer needs the JPEG encoder

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'notes.md').write_text(NOTES, encoding='utf-8')

    book = Workbook()
    sheet = book.active
    sheet.title = 'שימוש'
    sheet.append(['חודש', 'עובדים עם גישה', 'עובדים פעילים', 'שיעור פעילים (%)'])
    for month, rate in zip(MONTHS, RATES):
        sheet.append([month, ACCESS, ACCESS * rate // 100, rate])
    book.save(OUT / 'adoption.xlsx')

    deck = Presentation()
    for title, body in [('Pulse: סיכום רבעון ראשון', 'ינואר עד מרץ'),
                        ('21% מהעובדים פעילים בפברואר', 'מתוך העובדים עם גישה'),
                        ('הצעד הבא: שיפור הכניסה', 'כניסה עם חשבון החברה')]:
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = title
        slide.placeholders[1].text = body
    deck.save(OUT / 'pulse-q1-review.pptx')

    # A scan with no text layer: the studio should say it could not read it.
    scan = Image.new('RGB', (1240, 1754), 'white')
    draw = ImageDraw.Draw(scan)
    for y in range(200, 1500, 90):
        draw.rectangle([140, y, 1100, y + 30], fill='#d8d8d8')
    scan.save(OUT / 'nps-survey-scan.pdf')


if __name__ == '__main__':
    main()
