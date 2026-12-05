# AI Comedy Studio — πλάνο σταδιακής ολοκλήρωσης

## Τρόπος εργασίας

Κάθε παρτίδα περιέχει έως τρεις συνεκτικές βελτιώσεις. Κλείνει με λειτουργικό
αποτέλεσμα, ελέγχους και καταγραφή εκκρεμοτήτων. Τα επόμενα στάδια βασίζονται
στο προηγούμενο ελεγμένο αποτέλεσμα. Στόχος αρχείων: 150–500 γραμμές,
διάσπαση πριν τις 700. Οι σημερινές λειτουργίες βιβλιοθήκης παραμένουν
χρησιμοποιήσιμες σε κάθε στάδιο.

## Παρτίδα 1 — αξιοπιστία και διάγνωση (ολοκληρώθηκε: 0.2.0, 29/11/2026)

1. [x] Κοινό παράθυρο σφαλμάτων: ελληνικό μήνυμα, report ID, traceback,
   ενέργεια/provider/job, κουμπί αντιγραφής. Κάλυψη startup, Qt callbacks και
   background εργασιών. Αφαίρεση API keys από αναφορές και logs.
2. [x] Μικρά modules για studio layout, ταυτότητα, references και παραγωγή.
   Αμετάβλητο στιγμιότυπο των εισόδων πριν από enqueue· κανένα widget σε worker.
3. [x] Versioned migrations, SQLite online backups με έλεγχο ακεραιότητας,
   χειροκίνητη ανάκτηση διακοπεισών εργασιών και επανάχρηση επιτυχημένων βημάτων.

Κριτήρια: error-copy test με ελληνικά/traceback και απόκρυψη μυστικών,
αποτυχία worker/callback χωρίς νέκρωση ουράς, επανάνοιγμα legacy DB χωρίς
απώλεια δεδομένων, backup με WAL, ανάκτηση χωρίς επανάληψη επιτυχίας,
διατήρηση της ροής concept → master → παραλλαγές.

### Παραδοθέντα και επαληθεύσεις

- **56 tests passed** (`python -m pytest -q`), Ruff F/E9 χωρίς ευρήματα,
  headless UI smoke και native Windows UI reliability review.
- Το error dialog αντιγράφει όλο το ελληνικό κείμενο/traceback, ακόμη με κρυμμένα
  details. Περιλαμβάνει πλήρη HTTP error body/request ID, όταν διατίθενται.
  Ελέγχθηκαν startup, Qt slot, Python thread, worker και callback failures.
- Ελέγχθηκε απόκρυψη γνωστών keys, credential fields και συνήθων key formats
  σε report, clipboard, logs και job payloads. Δεν καταγράφονται locals/headers.
- Το `base_studio.py` αντικαταστάθηκε από σύνθεση μικρών modules στο
  `app/ui/studio/`. Progress και image settings μεταφέρθηκαν σε δικά τους modules.
  Υπάρχει test που επιβάλλει ανώτατο όριο 700 γραμμών για κάθε application module.
- Τα production plans παγώνουν prompt, model, references/fingerprints και έκδοση
  ταυτότητας πριν από την εκτέλεση. Ελέγχθηκε πρόσβαση στα widgets μόνο από το
  main thread και η διατήρηση εισόδων όταν αλλάζουν οι ρυθμίσεις όσο η ουρά περιμένει.
- Νέα «Διαχείριση εργασιών»: pause/resume, cancel, report, αποτελέσματα και ρητή
  συνέχεια. Κάθε εικόνα έχει checkpoint. Δοκιμάστηκε διακοπή/επανάνοιγμα, παράλειψη
  επιτυχίας, απουσία ολοκληρωμένου αρχείου, αποφυγή διπλής προσπάθειας και ακύρωση
  ενώ μία κλήση επιστρέφει αποτέλεσμα. Η επιτυχής απάντηση αποθηκεύεται πριν από ακύρωση.
- Έγινε διόρθωση race condition: το terminal callback παραδίδεται αφού αφαιρεθεί
  η εργασία από τη λίστα ενεργών εργασιών.
- Schema v2 με migration ledger και verified pre-migration backup. Ελέγχθηκαν
  legacy unversioned βάση, rollback αποτυχημένου migration και απόρριψη νεότερου schema.
- Backups βάσης: καθημερινά/manual, SHA-256 manifest, WAL-safe snapshot,
  έλεγχος και επαναφορά σε νέο αρχείο. Ελέγχθηκε ότι δεν αντικαθίσταται ανοιχτή βάση.
- Οπτικός έλεγχος των νέων error/job/backup οθονών· διορθώθηκε η αντίθεση του
  επιλεγμένου row στο σκοτεινό theme. Το review προκαλεί σκόπιμο mock σφάλμα.
- **Live API checks: δεν εκτελέστηκαν.** Τα cloud adapters ελέγχθηκαν με HTTP fakes.
  End-to-end cloud παραγωγή, πλήρες undo/redo και MP4 export έχουν τα δικά τους
  κριτήρια αποδοχής στις επόμενες παρτίδες.

**Επόμενη προγραμματισμένη παρτίδα:** Παρτίδα 3 — βιβλιοθήκη πλάνων και templates.

## Παρτίδα 2 — Image Studio (ολοκληρώθηκε: 0.3.0, 30/11/2026)

1. [x] Μεγάλο preview και σύγκριση master/candidate με κοινό zoom/pan.
2. [x] Χειροκίνητη επιλογή references, generate/edit υπάρχουσας εικόνας,
   πλήρες ιστορικό prompt, provider, model και εκδόσεων references.
3. [x] Mask editor, crop και σαφής έλεγχος δυνατοτήτων ανά μοντέλο.

Κριτήρια: περιορισμένη αλλαγή εικόνας ως νέο asset, καμία σιωπηρή
αντικατάσταση master, εμφανές unsupported mask και επαναφορά προηγούμενου.

### Παραδοθέντα και επαληθεύσεις

- Το placeholder αντικαταστάθηκε από λειτουργικό Image Studio με ιστορικό,
  πηγή/αποτέλεσμα, reference board, model controls και readable provenance panel.
- **80 tests passed**, Ruff F/E9 χωρίς ευρήματα, headless UI smoke και native
  Windows Image Studio review. Περιλαμβάνεται έλεγχος διάταξης στο ελάχιστο
  μέγεθος παραθύρου, με αναδίπλωση των πεδίων ώστε να μην κόβονται τα controls.
- Κοινό normalized zoom/pan, πραγματικά pixels πηγής, Fit και μεγάλο preview.
  Ελέγχθηκαν mouse pan, εναλλαγή candidate και resize/focus χωρίς μετατόπιση πηγής.
- Generate αποστέλλει μόνο επιλεγμένα references, με την επιλεγμένη σειρά.
  Edit χρησιμοποιεί ξεχωριστή source image. Αποθηκεύονται IDs, SHA-256, ονόματα,
  ρόλοι και εκδόσεις των reference owners μαζί με source/mask fingerprints.
- Πινέλο/γόμα δημιουργούν PNG RGBA στο μέγεθος της πηγής. Οι μη επιλεγμένες
  περιοχές παραμένουν αδιαφανείς. Απουσία υποστήριξης mask δεν προκαλεί σιωπηρή
  παράλειψη: απαιτείται explicit unmasked fallback, το οποίο καταγράφεται.
- Το crop εκτελείται τοπικά σε νέο PNG, με source link και pixel box. Ελέγχθηκαν
  EXIF orientation, crop/mask dimensions, απαραβίαστο πρωτοτύπου και pending approval.
  Τα EXIF-aware thumbnails χρησιμοποιούν versioned cache για ανανέωση παλιών previews.
- Capabilities/size/quality/ref limits ανά image model, τόσο στο Image Studio
  όσο και στα κοινά studio controls. Τα adapters απορρίπτουν μη έγκυρες εισόδους
  πριν από HTTP. Το OpenAI edit τοποθετεί πρώτο το source και στέλνει τη μάσκα.
- Η έγκριση νέου master και η αρχειοθέτηση του προηγούμενου είναι μία συναλλαγή.
  Ελέγχθηκε rollback αποτυχίας, ώστε να διατηρείται το προηγούμενο ενεργό master.
- Οι παλιές εργασίες request schema v1 παραμένουν ανακτήσιμες. Τα νέα edit/crop
  plans είναι schema v2, με durable source/mask inputs και per-image checkpoints.
  Η SQL δομή της βάσης παραμένει v2, καθώς τα νέα δεδομένα είναι versioned JSON.
- Εκτελέστηκε offline και native Windows Image Studio review με screenshots
  για mask, σύγκριση, unsupported mask, refs, history, crop και focus preview.
- **Live image API checks: δεν εκτελέστηκαν.** HTTP payload tests και offline
  mock flows καλύπτουν τη συμπεριφορά· η ποιότητα πραγματικών AI edits χρειάζεται
  έλεγχο με διαθέσιμα κλειδιά και ανθρώπινη έγκριση.

### Επιδιόρθωση εκκίνησης — 05/12/2026

- Αναπαράχθηκε αποτυχία του `python run.py` με το system interpreter:
  `ModuleNotFoundError: sqlalchemy`, πριν από την αρχικοποίηση του UI/logging.
- Το `run.py` χρησιμοποιεί πλέον dependency-light bootstrap και επιλέγει το
  `.venv` του project αυτόματα. Διατηρεί arguments/relative workspace paths και
  αποτρέπει αναδρομική επανεκκίνηση αν το περιβάλλον είναι κατεστραμμένο.
- Προστέθηκε `AI Comedy Studio.cmd` για εκκίνηση με το τοπικό `pythonw.exe`.
  Τα pre-UI Python errors εμφανίζονται σε αντιγράψιμο παράθυρο, με fallback
  χωρίς Qt και αποθηκευμένη αναφορά `logs/launcher-error.txt`.
- **86 tests passed**, Ruff F/E9 χωρίς ευρήματα. Ελέγχθηκαν handoff, pythonw,
  early import failure, missing-Qt fallback και εκκίνηση από διαφορετικό cwd.
- Επιβεβαιώθηκε `--version` από system `python` και `py`. Ο Windows launcher
  άνοιξε το πραγματικό workspace σε κανονικό, ορατό παράθυρο που ανταποκρίνεται.

## Παρτίδα 3 — βιβλιοθήκη πλάνων

1. [ ] Εγκεκριμένα πλάνα/αντιδράσεις με κάμερα, θέση κάθε χαρακτήρα,
   τοποθεσία, props και κοινή χρήση εικόνας σε πολλά επεισόδια.
2. [ ] Templates επεισοδίων και camera packs ανά τοποθεσία.
3. [ ] Φίλτρα, tags, αναζήτηση και προτάσεις επαναχρησιμοποίησης.

Κριτήρια: δεύτερο επεισόδιο χρησιμοποιεί εγκεκριμένο πλάνο του πρώτου χωρίς
νέα κλήση εικόνας ή αντιγραφή του αρχείου.

## Παρτίδα 4 — AI Director

1. [ ] Ιδέα → outline → σενάριο με Pydantic validation και πραγματικά IDs
   της επιλεγμένης σειράς. Απόρριψη ανύπαρκτων οντοτήτων/references.
2. [ ] Επεξεργάσιμο storyboard Episode → Scene → Shot → Dialogue,
   επιλογή εικόνας ανά πλάνο και αποθήκευση όλων των ενδιάμεσων σταδίων.
3. [ ] Κωμικό timing: παύσεις, reaction shots, punchline, templates και
   διάρκεια-στόχος. Ο χρήστης εγκρίνει πριν από μαζική παραγωγή.

## Παρτίδα 5 — επεξεργασία, consistency και κόστος

1. [ ] Πραγματικό undo/redo για ταυτότητες, references/master, πλάνα και AI edits.
2. [ ] Επεξήγηση ευρημάτων consistency, versions των πηγών και ένδειξη
   παλιωμένου ελέγχου. Οι βαθμολογίες είναι συμβουλευτικές.
3. [ ] Production plan, exact-request cache με ρητή επιλογή reuse/new,
   budget reservations για queued εργασίες, known/estimated/unknown χρεώσεις,
   επιλεκτική ανανέωση μόνο όσων επηρεάζονται από αλλαγή.

## Παρτίδα 6 — Voice Studio

1. [ ] Επιλογή και ακρόαση φωνής (με ελληνικό κείμενο), μόνιμο voice profile,
   ρυθμίσεις συναισθήματος και εισαγωγή ηχογραφήσεων.
2. [ ] Ξεχωριστό clip ανά ατάκα, cache και μέτρηση πραγματικής διάρκειας αρχείου.
3. [ ] Timestamps/alignment υποτίτλων με σαφή ένδειξη αν είναι ακριβή ή εκτιμώμενα.

## Παρτίδα 7 — timeline, preview, MP4

1. [ ] Κοινό timeline model για V1/V2/T1/A1/A2/A3, cuts, fades, pan/zoom,
   παύσεις και ασφαλή editing commands.
2. [ ] Qt preview και υπότιτλοι/highlight/safe areas στις αναλογίες
   9:16, 4:5, 1:1 και 16:9.
3. [ ] FFmpeg render/export presets με progress/cancel και ίδιο χρονισμό
   με το preview. End-to-end επεισόδιο 30–60 δευτερολέπτων.

## Παρτίδα 8 — φορητότητα και τελική έκδοση Windows

1. [ ] Export/import ολόκληρης σειράς με manifests, ασφάλεια archive paths,
   έλεγχο ελλιπών assets και επαναφορά backup σε νέα τοποθεσία.
2. [ ] Τελικό UI polish: drag/drop, shortcuts, responsive panels, σαφής
   κατάσταση αποθήκευσης/εργασιών και προσβασιμότητα.
3. [ ] Installer, FFmpeg diagnostics, packaged smoke tests και μικρά πραγματικά
   αιτήματα OpenAI/Gemini/ElevenLabs όταν υπάρχουν διαθέσιμα keys.

## Συνολικά κριτήρια αποδοχής

- Δύο χαρακτήρες, μία τοποθεσία, επεισόδιο 30–60s, κλείσιμο/επανάνοιγμα,
  δεύτερο επεισόδιο με τα ίδια references και MP4 με σωστό χρονισμό.
- Αλλαγή ατάκας δεν παράγει ξανά εικόνες. Αλλαγή πλάνου δεν μεταβάλλει άλλα.
- Κάθε μη αναμενόμενο σφάλμα δίνει αντιγράψιμη αναφορά χωρίς API keys.
- Επιτυχημένες/αμφίβολες χρεώσιμες εργασίες δεν επαναλαμβάνονται σιωπηρά.
- Preview/export, backup restore και undo/redo ελέγχονται με πραγματικά δεδομένα.

## Αρχική κατάσταση

- Υπάρχουσα βάση: libraries, approvals, concept/variants, settings, providers.
- Οι προηγούμενοι έλεγχοι χρησιμοποιούσαν mocks/HTTP fakes. Δεν έχει επιβεβαιωθεί
  πραγματική λειτουργία cloud APIs με ενεργά κλειδιά.
- Οι παρτίδες 1–2 έχουν ολοκληρωθεί. Οι παρτίδες 3–8 παραμένουν προγραμματισμένες.
