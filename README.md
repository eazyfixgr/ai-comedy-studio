# AI Comedy Studio

Windows desktop εφαρμογή για παραγωγή κωμικών επεισοδίων από στατικές AI εικόνες,
με μόνιμους χαρακτήρες, τοποθεσίες, αντικείμενα, references και έλεγχο κόστους.

Υλοποιημένη αρχιτεκτονική: **Python + PySide6 + SQLite + provider adapters**.
Η τρέχουσα έκδοση καλύπτει τη βιβλιοθήκη κόσμου, τα θεμέλια παραγωγής και το
**Image Studio**. AI Director, Voice Studio και μοντάζ/export εξελίσσονται στις
επόμενες παρτίδες.

Η έκδοση **0.3.0** ολοκληρώνει τη δεύτερη παρτίδα (Image Studio), πάνω στην
υποδομή αξιοπιστίας της 0.2.0. Το αναλυτικό πλάνο
για όλες τις επόμενες λειτουργίες βρίσκεται στο [`ROADMAP.md`](ROADMAP.md).

## Λήψη / Download

Κατέβασε το **AIComedyStudio-0.3.0-windows.exe** από τη σελίδα
[Releases](https://github.com/eazyfixgr/ai-comedy-studio/releases).
Είναι portable EXE για Windows — δεν χρειάζεται εγκατάσταση Python.

## Build portable EXE

Διπλό κλικ στο **`build_exe.bat`**. Χρησιμοποιεί το `.venv` και το PyInstaller,
και δημιουργεί:

```
release/AIComedyStudio-<version>-windows.exe
```

Άλλαξε το `build_version.json` πριν από κάθε release.

## Τι λειτουργεί τώρα

- Dashboard με στατιστικά, σειρές, πρόσφατες εργασίες και κατάσταση providers.
- Series Manager: σειρές, ύφος, γλώσσα, χιούμορ, επεισόδια.
- Character Studio: ταυτότητα, locked attributes/forbidden changes, φωνή,
  concept candidates, **Approve as Master**, παραλλαγές, references, version history.
- Location Studio: χώροι/αυτοκίνητα με master όψεις και παραλλαγές γωνιών.
- Props Library: επαναχρησιμοποιούμενα αντικείμενα.
- Image Studio με μεγάλη σύγκριση πηγής/αποτελέσματος, κοινό relative zoom/pan,
  χειροκίνητα references, generate/edit, μάσκα με πινέλο/γόμα, τοπικό crop,
  αναγνώσιμο ιστορικό prompt και provenance με fingerprints/εκδόσεις references.
- Import εικόνας από δίσκο (PNG/JPG/WebP) ως pending ή approved reference και
  export εγκεκριμένης εικόνας με Save As.
- Επαναφορά παλιάς έκδοσης ταυτότητας (version history) ως νέα έκδοση.
- Consistency engine: μόνο εγκεκριμένα references, content hashes, vision report,
  approvals/withdraw/reject και **καμία αυτόματη αντικατάσταση** εγκεκριμένου asset.
- Job Queue με αμετάβλητα production plans, pause/cancel, checkpoints ανά εικόνα
  και χειροκίνητη συνέχεια μετά από διακοπή, παραλείποντας επιτυχημένα βήματα.
- Κοινό παράθυρο σφαλμάτων με traceback, στοιχεία εργασίας/provider, πλήρες API
  error response και **«Αντιγραφή σφάλματος»**, με απόκρυψη API keys.
- Versioned migrations και επαληθευμένα SQLite backups πριν από migration και
  καθημερινά, μέσω του SQLite backup API (περιλαμβάνονται οι αλλαγές του WAL).
- API keys στο **Windows Credential Manager** (keyring), όχι σε JSON/DB.
- Providers: **OpenAI**, **Google Gemini**, **ElevenLabs** και **Mock (offline)**.
- Budgets/εκτιμήσεις κόστους και caching υποδομή (content hash).
- Placeholders για AI Director, Voice Studio, Video Editor, Export,
  με τα σχετικά DB schemas ήδη ορισμένα.

## Εγκατάσταση (Windows)

Απαιτείται Python 3.11+ και προαιρετικά FFmpeg για μελλοντικό export.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Ή εγκατάσταση ως πακέτο:

```powershell
pip install -e .
ai-comedy-studio
```

### Κανονική εκκίνηση με διπλό click

Στα Windows άνοιξε το **`AI Comedy Studio.cmd`**. Χρησιμοποιεί απευθείας την
Python του `.venv` και ανοίγει την εφαρμογή χωρίς μόνιμο παράθυρο κονσόλας.

Το **`run.py`** επιλέγει επίσης αυτόματα το `.venv`, ακόμη κι αν το Explorer ή
το `python` του συστήματος το ξεκινήσει με διαφορετικό interpreter. Σφάλματα
φόρτωσης πακέτων εμφανίζονται σε αντιγράψιμο παράθυρο πριν φορτωθεί το κύριο UI.
Η τελευταία τέτοια αναφορά αποθηκεύεται στο
`%APPDATA%\AIComedyStudio\logs\launcher-error.txt`.

Το workspace δημιουργείται προεπιλεγμένα στο:

`%USERPROFILE%\Documents\AI Comedy Studio`

Εκεί βρίσκονται `database/studio.db`, `library/` και `cache/`.
Οι ρυθμίσεις/logs βρίσκονται στο `%APPDATA%\AIComedyStudio`.

## Πρώτα βήματα

1. Άνοιξε **Ρυθμίσεις → AI providers**.
2. Πρόσθεσε API key για OpenAI, Gemini ή ElevenLabs και πάτησε **Έλεγχος σύνδεσης**.
3. Διάλεξε default providers και πάτησε **Αποθήκευση προεπιλογών**.
4. Χωρίς κλειδιά, άφησε τους **Mock** providers: όλη η ροή δουλεύει offline με
   placeholder εικόνες/ήχο.
5. Πήγαινε **Σειρές → Νέα σειρά** (ή **Φόρτωση δείγματος** στο Dashboard).
6. **Χαρακτήρες → Παραγωγή concept → Έγκριση ως Master**.
7. **Παραγωγή παραλλαγών** → έλεγχος στις καρτέλες «Προς έλεγχο» → Έγκριση.

Οι παραλλαγές δεν αντικαθιστούν το master. Κάθε generation αποθηκεύεται ως νέο
αρχείο και κάθε έγκριση/επεξεργασία περνά από references και version history.

## Image Studio — χρήση

1. Άνοιξε **Στούντιο εικόνων** και διάλεξε σειρά/οντότητα. Εναλλακτικά, διπλό
   click σε ένα reference ή candidate ανοίγει την εικόνα στο studio.
2. Αριστερά φαίνεται το ιστορικό εικόνων. Click επιλέγει το δεξί αποτέλεσμα·
   διπλό click το ορίζει ως αριστερή πηγή. Το κουμπί **Πηγή από Master**
   επαναφέρει το εγκεκριμένο master ως πηγή σύγκρισης/edit.
3. Ροδέλα για zoom, σύρσιμο για pan, **Fit** και **100%** για pixels πηγής.
   Το κοινό zoom είναι σχετικό προς το Fit κάθε εικόνας. Το **Μεγάλο preview**
   κρύβει τα side panels, διατηρώντας τη θέση/μεγέθυνση.
4. Στο **Νέα εικόνα** αποστέλλονται μόνο τα επιλεγμένα **Refs**. Στο **Edit**
   αποστέλλεται η αριστερή πηγή μαζί με τα επιλεγμένα references της σειράς.
   Το όριο του μοντέλου περιλαμβάνει την πηγή και αποφεύγονται διπλές εικόνες.
5. Για στοχευμένο edit, διάλεξε **Πινέλο μάσκας** στο αριστερό preview. Οι
   περιοχές που ζωγραφίζεις εξάγονται ως διαφανείς σε PNG RGBA. Η γόμα τις
   επαναφέρει σε προστατευμένες. Το πινέλο μετριέται σε pixels της πηγής.
6. Αν το μοντέλο δεν δέχεται mask, η εκτέλεση με μάσκα μπλοκάρεται. Μπορείς
   να επιλέξεις ρητά **edit χωρίς μάσκα**· η επιλογή καταγράφεται στο ιστορικό.
7. Το **Τοπικό crop** χρησιμοποιεί το πλαίσιο του αριστερού preview και
   δημιουργεί νέο PNG χωρίς API. Preview, mask και crop μοιράζονται τις ίδιες
   EXIF-oriented συντεταγμένες, ενώ το πρωτότυπο παραμένει στο αρχικό αρχείο.
8. Κάθε αποτέλεσμα μπαίνει **προς έλεγχο**. **Έγκριση reference** και
   **Έγκριση ως Master** είναι ξεχωριστές ενέργειες. Η αλλαγή master γίνεται
   ατομικά μαζί με την αρχειοθέτηση του προηγούμενου.
9. Η καρτέλα **Στοιχεία** εμφανίζει prompt, provider/model, πηγή, μάσκα,
   reference versions και προαιρετικά όλα τα τεχνικά metadata. Η **Προηγούμενη
   εικόνα** προβάλλει το προηγούμενο asset χωρίς νέα παραγωγή.

Το offline mock edit είναι οπτική χρωματική προσομοίωση: επιτρέπει έλεγχο της
ροής/μάσκας χωρίς να προσποιείται πραγματική AI αλλαγή έκφρασης.

## Σφάλματα, ανάκτηση εργασιών και backups

- Σε σφάλμα πάτησε **Αντιγραφή σφάλματος**. Αντιγράφεται ολόκληρη η τεχνική
  αναφορά, ακόμη κι όταν οι λεπτομέρειες είναι κρυμμένες. Περιλαμβάνει report ID,
  έκδοση, traceback, job/provider και HTTP request ID όταν παρέχεται.
- Στο Dashboard πάτησε **Διαχείριση εργασιών…** για pause/resume, ακύρωση,
  αποθηκευμένη αναφορά σφάλματος, αποτελέσματα και συνέχεια εκκρεμών βημάτων.
- Το restart δεν εκτελεί αυτόματα εργασίες. Η συνέχεια κρατά το αρχικό prompt,
  μοντέλο και references και παραλείπει έγκυρα checkpoints. Αν λείπει ήδη
  ολοκληρωμένη εικόνα, ζητείται αποκατάσταση αντί για σιωπηρή νέα παραγωγή.
- Μία διακοπείσα χρεώσιμη κλήση μπορεί να έχει φτάσει στον provider. Απαιτείται
  ρητή επιβεβαίωση πριν από νέα προσπάθεια. Αυτόματο retry γίνεται μόνο για
  ρητό rate-limit rejection (HTTP 429), με περιορισμένο backoff.
- Στις **Ρυθμίσεις → Backups βάσης** δημιουργείς/ελέγχεις snapshot και κάνεις
  επαναφορά σε **νέο αρχείο**. Η ανοιχτή βάση δεν αντικαθίσταται.
- Τα snapshots βρίσκονται στο `workspace/backups/database/`, με SHA-256 manifest.
  Κρατούνται μέχρι 20 ημερήσια backups· manual και pre-migration διατηρούνται.
- Τα backups αυτά περιλαμβάνουν **τη βάση, όχι τα αρχεία εικόνων/ήχων**. Η library
  πρέπει να διατηρείται μαζί με το workspace. Πλήρες portable archive έχει
  προγραμματιστεί στην παρτίδα 8.

## Providers — σημειώσεις

| Κατηγορία | Υλοποίηση | Σημείωση |
| --- | --- | --- |
| LLM | OpenAI chat, Gemini generateContent | Structured JSON με validation |
| Images | gpt-image-1 / DALL·E, Gemini image | References όπου υποστηρίζονται |
| Vision | OpenAI vision, Gemini vision | Advisory consistency scores |
| Speech | ElevenLabs | Voice profile ανά χαρακτήρα |

- Το OpenAI `gpt-image-1` υποστηρίζει reference edits και mask, αλλά μπορεί να
  απαιτεί organization verification στον λογαριασμό.
- Το Gemini adapter χρησιμοποιεί image references αλλά όχι masks.
- Οι δυνατότητες εικόνας είναι δηλωμένες **ανά μοντέλο** στο
  `app/ai/providers/image_capabilities.py`. Άγνωστο model ID δεν αποκτά αυτόματα
  editing/mask δυνατότητες. Η διαθεσιμότητα στον λογαριασμό ελέγχεται ξεχωριστά.
- Ο adapter χρησιμοποιεί DALL·E μόνο για νέα εικόνα χωρίς references/mask.
  Οι GPT Image και Gemini Image διαδρομές έχουν ξεχωριστά capabilities.
- Τα μοντέλα/τιμές αλλάζουν· όλα τα model IDs είναι ρυθμίσιμα.
- Τα κόστη και τα consistency scores είναι **εκτιμήσεις**, όχι εγγυημένες χρεώσεις
  ή αυτόματη έγκριση.
- Τα κλειδιά δεν γράφονται ποτέ σε logs, JSON ή SQLite.

## Δομή κώδικα

```text
app/
  main.py, context.py, config.py
  core/          diagnostics/redaction, settings, job queue, production submission
  database/      models, repositories, migrations, verified SQLite backups
  schemas/       immutable job plans, provider DTOs, storyboard models
  ai/
    providers/   OpenAI, Gemini, ElevenLabs, Mock, registry, pricing
    services/    generation orchestration (no Qt)
    prompt_compiler.py, reference_resolver.py
  media/         asset store, thumbnails
  ui/            shared error dialog, jobs/recovery, backup tools
    studio/      separate layout, entity editing, references, generation UI
    image_studio/ viewer, canvas/tools, reference board, history, controls/actions
tests/           repository, provider, prompt, UI tests
scripts/         smoke_ui.py
```

Κανόνες που τηρούνται:

- Το UI δεν καλεί ποτέ απευθείας AI APIs· όλα περνούν από Job Queue + services.
- Τα providers δεν γνωρίζουν τίποτα για PySide6.
- Κάθε repo operation ανοίγει δικό του SQLAlchemy session (ασφαλές για worker threads).
- Asset files δεν διαγράφονται όταν γίνεται regeneration.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts\smoke_ui.py
```

Το UI smoke τρέχει headless με `QT_QPA_PLATFORM=offscreen`.

Για αναλυτικό offline έλεγχο των νέων οθονών και screenshots:

```powershell
.\.venv\Scripts\python.exe scripts\ui_review.py --output "$env:TEMP\AIComedyStudio-review"
.\.venv\Scripts\python.exe scripts\ui_review.py --native --output "$env:TEMP\AIComedyStudio-native"
```

Το review προκαλεί **ελεγχόμενη δοκιμαστική αποτυχία** στη δεύτερη mock εικόνα,
ώστε να ελεγχθούν report/copy και η διατήρηση της πρώτης. Χρησιμοποιεί προσωρινό
workspace και δεν καλεί cloud APIs. Υπάρχει επίσης έλεγχος που αποτυγχάνει αν
χειρόγραφο module εφαρμογής υπερβεί τις 700 γραμμές.

Για την πλήρη offline ροή Image Studio (edit/mask, unsupported-mask UI,
ιστορικό/references, crop και focus preview):

```powershell
.\.venv\Scripts\python.exe scripts\ui_review_image_studio.py --output "$env:TEMP\AIComedyStudio-images"
.\.venv\Scripts\python.exe scripts\ui_review_image_studio.py --native --output "$env:TEMP\AIComedyStudio-images-native"
```

## Roadmap

- **Milestone 3:** AI Director, structured storyboard, scenes/shots.
- **Image Studio:** compare, edits/mask, reference board και crop έχουν υλοποιηθεί.
  Η αναζήτηση reusable shots και το exact-request cache έχουν τις δικές τους παρτίδες.
- **Milestone 5:** Voice clips/timestamps, timeline, subtitles, FFmpeg export.
- **Milestone 6:** portable archives, packaged recovery/UI tests, installer.

Τα επιμέρους στάδια υλοποιούνται σε παρτίδες έως τριών βελτιώσεων όπως ορίζει
το `ROADMAP.md`. Οι πραγματικές συνδέσεις cloud απαιτούν ξεχωριστό live έλεγχο
με διαθέσιμα API keys· οι τρέχοντες αυτοματοποιημένοι έλεγχοι χρησιμοποιούν mocks.

Εκτός πρώτης έκδοσης: lip-sync, AI video generation, 3D/Blender, cloud collaboration.
