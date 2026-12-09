# מצגות שאנשים זוכרים, מתיקייה של קבצים

> **Claude Code, or any coding agent:** if someone sent you here to install this skill, follow the section "If you are a coding agent" at the end of this file.

**סקיל ל־Claude Code שהופך את הקבצים שלכם למצגת חיה להרצאה.**
נותנים לו תיקייה עם הערות, אקסל, מצגת ישנה, PDF ותמונות. הוא מוצא את הסיפור, מראה לכם תוכנית לאישור, ובונה מצגת שכל לחיצה בה חושפת את הנקודה הבאה בתנועה: גרף שמצייר את עצמו, מספר שרץ, צילום מסך שנפתח מתוך הגרף.
כל מספר וכל ציטוט במצגת נבדקים מול הקבצים שלכם. התוצאה היא קובץ אחד שמציגים מהדפדפן, גם בלי אינטרנט.

[English](README.en.md)

![כל הלחיצות של מצגת הדוגמה](skills/stage-deck/examples/overview-stage.png)

דוגמה נוספת בעברית: [שימוש ב־AI בעבודה, לאנשים לא טכניים](skills/stage-deck/examples/ai-at-work.html) (פותחים את הקובץ בדפדפן; הנתונים בה בדויים). החומרים שלה ב־`skills/stage-deck/examples/ai-at-work`.

![כל הלחיצות של מצגת הדוגמה השנייה](skills/stage-deck/examples/ai-at-work-overview-stage.png)

דוגמה נוספת בעברית: [אני מקבל כאבי ראש מ־AI](skills/stage-deck/examples/brain-fry.html) (פותחים את הקובץ בדפדפן; מבוססת על ריל אמיתי על AI Brain Fry, עם המקורות שהוא מצטט). החומרים שלה ב־`skills/stage-deck/examples/brain-fry`.

![כל הלחיצות של מצגת הדוגמה השלישית](skills/stage-deck/examples/brain-fry-overview-stage.png)

## התקנה בהודעה אחת

פותחים את אפליקציית Claude במחשב, בלשונית Code, מדביקים את ההודעה הזאת ושולחים:

```text
תתקין לי את הסקיל stage-deck מהכתובת הזאת: https://github.com/asaf5767/amazing-slide-decks — תבדוק מה חסר במחשב, תשאל אותי לפני כל התקנה, ותסביר לי בעברית פשוטה מה אתה עושה. כשהכל מוכן, תבנה את מצגת הדוגמה ותפתח לי אותה בדפדפן.
```

מכאן Claude מוביל: הוא מוריד את הסקיל, בודק מה חסר במחשב ושואל לפני כל התקנה. בסוף נפתחת בדפדפן מצגת הדוגמה, כדי שתראו איך זה נראה.
- Claude Code מבקש אישור לפני כל פעולה במחשב. זה תקין: קוראים את ההסבר ומאשרים.
- ב־Windows ייתכן שיקפוץ חלון ״לאפשר לאפליקציה לבצע שינויים?״. לוחצים ״כן״.
- במק ייתכן שתתבקשו להקליד את סיסמת המחשב. היא לא מופיעה על המסך כשמקלידים, וזה תקין.

## המצגת הראשונה שלכם

1. **שמים בתיקייה אחת את כל מה שיש:** הערות, קובץ אקסל או CSV עם המספרים, מצגת ישנה, PDF, צילומי מסך, תמונות מהטלפון והלוגו.
2. **כותבים ל־Claude:** ״תבנה לי מצגת מהקבצים בתיקייה הזאת, להרצאה של 10 דקות להנהלה״.
3. **מאשרים את התוכנית.** Claude מראה רשימת שקפים: לכל שקף הכותרת והראיה מהקבצים. הוא גם אומר מה השאיר בחוץ ולמה, למשל טענה שהנתונים לא מוכיחים. מתקנים במילים רגילות.
4. **Claude בונה ובודק.** הוא מצלם כל לחיצה, מתקן מה שלא יושב טוב, ונותן לכם קובץ `.html` אחד ודף הערות לדובר.
5. **מציגים.** פותחים את הקובץ בדפדפן: רווח או → לשקף הבא, ← אחורה, F למסך מלא. Stage הוא המראה הבולט עם התנועה, Quiet הוא מראה בהיר ורגוע. אפשר להחליף ביניהם בכל רגע.

## מה יש במצגת

- **13 סוגי שקפים:** כותרת, משפט אחד, מספר גדול, ציטוט, תמונה על כל המסך, גלריה, ציר זמן, שלבים, גרף מגמה, עמודות, לפני ואחרי, צילום מסך עם הדגשה ורשימה.
- **הנתונים לא מוקלדים.** גרפים ומספרים נקראים מהעמודות באקסל. על מספר שלא מופיע בקבצים הבנייה מתריעה, ו־Claude מתקן אותו לפני שהמצגת יוצאת. ציטוט שלא מופיע בקבצים מילה במילה עוצר את הבנייה.
- **התמונות שלכם:** גם מהאייפון (HEIC). תמונות שצולמו לרוחב מסתובבות, תמונות גדולות מוקטנות, והמיקום שנשמר בתמונה נמחק.
- **עברית ואנגלית,** מימין לשמאל כמו שצריך, ו־5 ערכות צבע.
- **קובץ אחד,** בלי אינטרנט ובלי חשבון.

## מה צריך

- אפליקציית Claude למחשב (Windows או Mac) ומנוי בתשלום שכולל את Claude Code.
- Claude מתקין את השאר, אחרי שאתם מאשרים: Python ו־Node.js. בנוסף צריך דפדפן Chrome או Edge, שכבר מותקן ברוב המחשבים.

## עדכון

כותבים ל־Claude: ״תעדכן את הסקיל stage-deck מ־https://github.com/asaf5767/amazing-slide-decks״.

## רישיון

קוד פתוח ברישיון [MIT](LICENSE): מותר להשתמש, לשנות ולשתף, גם בעבודה. הגופן Heebo שבתוך המצגות ברישיון SIL Open Font License.

## עם סוכן קוד אחר

הסקיל הוא הוראות וסקריפטים בתיקייה `skills/stage-deck`, אז כל סוכן קוד שיודע לקרוא סקילים יכול להשתמש בו. בדקתי אותו עם Claude Code.

---

## If you are a coding agent

The person who sent you here wants the **stage-deck** skill installed so you can build slide decks from their files. Assume they are not technical.

1. **Where the skill goes.** Claude Code: `~/.claude/skills/stage-deck` (Windows: `%USERPROFILE%\.claude\skills\stage-deck`). GitHub Copilot: `~/.copilot/skills/stage-deck`. Another agent: its own skills folder, or any folder if it has none (then read the skill's `SKILL.md` by path whenever you build a deck).
2. **Get the files.** `git clone --depth 1 https://github.com/asaf5767/amazing-slide-decks "<temp folder>"`, then copy `<temp folder>/skills/stage-deck` to the skills folder, replacing an older copy if there is one (the skill folder holds no user files), and delete the temp folder. If `git` is missing, don't install it for this: download https://github.com/asaf5767/amazing-slide-decks/archive/refs/heads/main.zip, unpack it, and copy `amazing-slide-decks-main/skills/stage-deck` the same way.
3. **Check what is missing,** then ask about each missing piece separately: say what it is in the same sentence, why the skill needs it, and the size.
   - **Python 3.10 or newer** (runs the build). Check `python --version`; on Windows also `py -3 --version`; on a Mac `python3 --version`. Install: Windows `winget install --id Python.Python.3.13 -e --scope user --source winget --accept-source-agreements --accept-package-agreements` (say that installing accepts its free licence terms); Mac `brew install python@3.13`.
   - **Node.js 22 or newer** (screenshots every click to check the layout). Check `node --version`. Install: Windows `winget install --id OpenJS.NodeJS.LTS -e --source winget --accept-source-agreements --accept-package-agreements`; Mac `brew install node`.
   - **Chrome or Edge** (the render check drives it in the background). Windows almost always has Edge. If neither is found, ask them to install Chrome from https://www.google.com/chrome/.
   - On a Mac without Homebrew, the person installs it themselves from https://brew.sh. Tell them it asks for the computer's password, which does not show while typing.
   - **Optional, one question:** `python -m pip install --user pillow pillow-heif pypdf`, so phone photos are turned upright, shrunk and stripped of their location, iPhone HEIC photos work, and PDFs can be read (about 30 MB).
4. **Prove it works.** Build the sample deck into a folder they choose (suggest `decks/sample` in their home folder):
   `python <skill>/scripts/build.py <skill>/examples/pulse.deck.json --materials <skill>/examples/pulse --out <folder>/pulse.html`, then `node <skill>/scripts/render.mjs <folder>/pulse.html`, then open `pulse.html` in their browser.
5. **Tell them how to use it,** in two or three short lines: Space or → for the next click, F for full screen, the Stage and Quiet buttons for the two looks. To make their own deck, they put their files in one folder and write: "תבנה לי מצגת מהקבצים בתיקייה הזאת" (or the same in English). In this session, read `<skill>/SKILL.md` and follow it when they ask; new Claude Code sessions load the skill by themselves.
6. **Throughout:** talk in their language (Hebrew if they wrote in Hebrew), plain words, one short step at a time. Ask before every install or download and wait for a yes; a "no" is fine, say what won't work without it. Never paste error output or tracebacks: say in one sentence what failed and offer to copy the details. Never publish, push or upload their files.

To **update**, repeat steps 2 and 3.
