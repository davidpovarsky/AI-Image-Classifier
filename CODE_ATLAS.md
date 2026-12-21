# סיווג תמונות · iOS

<!-- code-atlas-live-sync-20261221 -->
## קטלוג חי לענף הנוכחי (`codex/pureline-classifier-portable-20261215`)

- **מאגר:** `davidpovarsky/AI-Image-Classifier` · **ענף:** `codex/pureline-classifier-portable-20261215` · **בסיס מסונכרן:** `ef587bb45c29` · **תאריך סנכרון:** `2026-12-21`
- **סה״כ נתיבים במעקב (אחרי ניקיון):** `204` · **תיקיות קוד:** `34`
- **קבצי הקטלוג החי:** [תיקיות מימוש](.github/code-atlas/current/MODULES.md) · [עץ מלא](.github/code-atlas/current/TREE.txt) · [מפתח נתיבים](.github/code-atlas/current/paths.tsv) · [הצהרות קוד](.github/code-atlas/current/symbols.tsv)
- **כללי נקיות וראיות:** [`EVIDENCE_ARCHIVE.md`](EVIDENCE_ARCHIVE.md) · [`.github/workflows/evidence-hygiene-guard.yml`](.github/workflows/evidence-hygiene-guard.yml)

### עץ ברמה העליונה (codex/pureline-classifier-portable-20261215)

```text
  .github/  (4)
  .gitignore
  AGENTS.md
  AI-Image-Classifier/  (40)
  AI-Image-Classifier.xcodeproj/  (2)
  AI-Image-ClassifierTests/  (1)
  CLAUDE.md
  CODE_ATLAS.md
  CrossPlatformImageFilter/  (124)
  EVIDENCE_ARCHIVE.md
  LOCAL_SERVER.md
  PROJECT_BOARD.md
  README.md
  Screenshots/  (5)
  docs/  (1)
  scripts/  (2)
  tools/  (17)
```

### התפלגות נתיבים (codex/pureline-classifier-portable-20261215)

| סוג משוער | כמות | דוגמאות |
|---|---:|---|
| מימוש | 53 | `AI-Image-Classifier/App/AI_Image_ClassifierApp.swift` · `AI-Image-Classifier/Configuration/MobileCLIPPromptConfiguration.swift` |
| תיעוד | 38 | `AGENTS.md` · `CLAUDE.md` |
| מודלים וחוזים | 33 | `AI-Image-Classifier/LocalServer/APIModels.swift` · `AI-Image-Classifier/Models/ImageSafetyModels.swift` |
| בדיקות | 21 | `AI-Image-ClassifierTests/PersonClassifierTests.swift` · `CrossPlatformImageFilter/tests/fixtures/required_response_fields.json` |
| שירותים וליבה | 17 | `AI-Image-Classifier/Services/CameraService.swift` · `AI-Image-Classifier/Services/CoreMLService.swift` |
| מסכים וממשק | 15 | `AI-Image-Classifier/LocalServer/LocalServerView.swift` · `AI-Image-Classifier/ViewModels/CameraViewModel.swift` |
| משאבים ונכסים | 14 | `.gitignore` · `AI-Image-Classifier/Resources/Assets.xcassets/AccentColor.colorset/Contents.json` |
| בנייה וכלים | 13 | `.github/workflows/build-desktop-image-filter.yml` · `.github/workflows/build-unsigned-ipa.yml` |
<!-- /code-atlas-live-sync-20261221 -->

[תיקיות מימוש](.github/code-atlas/MODULES.md) · [עץ מלא](.github/code-atlas/TREE.txt) · [מפתח נתיבים](.github/code-atlas/paths.tsv) · [הצהרות נבחרות](.github/code-atlas/symbols.tsv)

**בחירת גרסה** · המדריך להלן מתייחס לענף ברירת המחדל `main`. לפני עריכה השוו את ענף העבודה ואת מזהה הגרסה. המפה מתעדת את מבנה הפרויקט ואינה מעניקה הרשאות כתיבה.

**davidpovarsky/AI-Image-Classifier** · [עץ הגרסה](https://github.com/davidpovarsky/AI-Image-Classifier/tree/86f69c78acccaf011a5b043ba99b08af22c17b0d/) · 30 נתיבים

`main` · `86f69c78acccaf011a5b043ba99b08af22c17b0d`

מקור ההשוואה — [goutamroy/AI-Image-Classifier](https://github.com/goutamroy/AI-Image-Classifier/tree/48a2439428475b0b3260859d263ba7ea34ae41d8) · 48a2439428475b0b3260859d263ba7ea34ae41d8

## משימה לדוגמה · הצגת תוצאת זיהוי

| תפקיד | מקום בעץ | דוגמה או הצהרה | השוואת הדוגמה |
|---|---|---|---|
| הרצת המודל | [`AI-Image-Classifier/Services/CoreMLService.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Services/CoreMLService.swift) | ↩ [CoreMLService](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Services/CoreMLService.swift#L64) | זהה למקור |
| תוצאה | [`AI-Image-Classifier/Models/PredictionResult.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Models/PredictionResult.swift) | ↩ [PredictionResult](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Models/PredictionResult.swift#L9) | זהה למקור |
| מצב | [`AI-Image-Classifier/ViewModels/ImageRecognitionViewModel.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/ViewModels/ImageRecognitionViewModel.swift) | ↩ [ImageRecognitionViewModel](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/ViewModels/ImageRecognitionViewModel.swift#L13) | זהה למקור |
| מסך | [`AI-Image-Classifier/Views/ImageRecognitionView.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Views/ImageRecognitionView.swift) | ↩ [ImageRecognitionView](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Views/ImageRecognitionView.swift#L13) | זהה למקור |

בדקו תוצאה ללא זיהוי והרשאת מצלמה חסרה. שינוי בתווית תוצאה שייך למסך או למצב התצוגה.

## איפה משלבים שינוי

| תפקיד | מקום בעץ | דוגמה או הצהרה | השוואת הדוגמה |
|---|---|---|---|
| מצלמה | [`AI-Image-Classifier/Services/CameraService.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Services/CameraService.swift) | ↩ [CameraService](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Services/CameraService.swift#L12) | זהה למקור |
| קול | [`AI-Image-Classifier/Services/SpeechService.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Services/SpeechService.swift) | ↩ [SpeechService](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Services/SpeechService.swift#L13) | זהה למקור |
| מסגרת | [`AI-Image-Classifier/Views/ContentView.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Views/ContentView.swift) | ↩ [ContentView](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Views/ContentView.swift#L10) | זהה למקור |

הטבלה מתארת סדר בדיקה מומלץ. הדוגמאות בתיקיות הן נקודות עיון. התאימו את השינוי למחלקה או לממשק הקיימים לאחר בדיקת הקריאות והבעלות.

## לפני כתיבה ובדיקות

1. בדקו את הענף ואת השינויים המקומיים. קראו את הוראות המאגר והוראות התיקיות החלות על הקובץ. [`AGENTS.md`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AGENTS.md)
2. השוו את שורות היעד למקור ולהיסטוריה. שמרו את קוד המקור ואת החוזים הקיימים. הרחבה מקומית שייכת לשכבת הפורק. נתיב חדש או שונה אינו הוכחת בעלות.
3. ודאו שהקובץ נכלל ביעד, בחבילה או ברישום הנכון. [`AI-Image-Classifier.xcodeproj/project.pbxproj`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier.xcodeproj/project.pbxproj)
4. התחילו בבדיקה הקרובה לפעולה, שחזרו את המקרה המקורי והוסיפו מקרה גבול. לא זוהה קובץ בדיקה ייעודי לפי שמות. בדקו הוראות במאגר ובצרכן.
5. ודאו שההפרש כולל רק את השינוי שלכם. תעדו גרסה, קבצים ובדיקות בפועל.

```sh
git status --short --branch
git rev-parse HEAD
git log -5 --oneline -- "AI-Image-Classifier/Services/CoreMLService.swift"
git diff --check
```

## עץ ברמה העליונה

```text
  .github/  (1)
  AGENTS.md
  AI-Image-Classifier/  (17)
  AI-Image-Classifier.xcodeproj/  (2)
  Screenshots/  (5)
  scripts/  (1)
```

## אינדקס לפי שמות ונתיבים

| סוג משוער | כמות | דוגמאות |
|---|---:|---|
| בנייה וכלים | 4 | [`scripts/validate-project-board.sh`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/scripts/validate-project-board.sh) · [`AI-Image-Classifier.xcodeproj/project.pbxproj`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier.xcodeproj/project.pbxproj) |
| מימוש נוסף | 1 | [`AI-Image-Classifier/App/AI_Image_ClassifierApp.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/App/AI_Image_ClassifierApp.swift) |
| מודלים וחוזים | 1 | [`AI-Image-Classifier/Models/PredictionResult.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Models/PredictionResult.swift) |
| שירותים וגישור | 3 | [`AI-Image-Classifier/Services/CameraService.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Services/CameraService.swift) · [`AI-Image-Classifier/Services/CoreMLService.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Services/CoreMLService.swift) |
| מצב ובקרים | 3 | [`AI-Image-Classifier/ViewModels/ImageRecognitionViewModel.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/ViewModels/ImageRecognitionViewModel.swift) · [`AI-Image-Classifier/ViewModels/VoiceViewModel.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/ViewModels/VoiceViewModel.swift) |
| מסכים ותצוגה | 5 | [`AI-Image-Classifier/Views/ContentView.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Views/ContentView.swift) · [`AI-Image-Classifier/Views/ImageRecognitionView.swift`](https://github.com/davidpovarsky/AI-Image-Classifier/blob/86f69c78acccaf011a5b043ba99b08af22c17b0d/AI-Image-Classifier/Views/ImageRecognitionView.swift) |

העץ משקף את גרסת המקור שלפני הוספת המדריך. הסיווג האוטומטי הוא כלי איתור. סימוני ההצהרות נלקחו מסריקה טקסטואלית של קובצי מפתח לפי מזהה Git. היקף הבדיקות במדריך הוא המלצה בלבד.
