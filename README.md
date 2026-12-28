# Phys Notes v48

Market Trends → Report date opens any saved JSearch report. Dates use UTC. A forced refresh updates the same day's report. A failed run leaves the last successful data available. Reports are retained without the old 90-day cutoff. No backfill is performed for missing days. Use persistent PostgreSQL and backups on Heroku. Existing reports work without a schema migration.

Use /#jobs/YYYY-MM-DD for a dated report or /market-trends/?date=YYYY-MM-DD for its JSON. The graph stops on that date and displays up to 30 reports. Historical job links load the saved posting description. External application links can expire.

# Phys Notes v46

On Heroku, set a stable SECRET_KEY and use persistent PostgreSQL. PHYS_NOTES_DATABASE_URL takes precedence over the Heroku DATABASE_URL. Confirm the destination and back up your existing database before changing it. Switching URLs does not copy data. The Procfile migrates before starting Gunicorn, including on an ephemeral SQLite web dyno. SQLite is for testing only and resets when that dyno is replaced. Debug output is disabled on Heroku. Set SITE_URL to the public origin for canonical URLs and the sitemap.

Check the release with python manage.py check_jsearch and python manage.py refresh_market --force on the shared database. The board searches both publishers in parallel unless one is selected. The daily market batch can use 24 JSearch requests. Empty refreshes retain the last usable snapshot and retry after three hours. Check /market-trends/ for asof, stale, warning and per-area partial status.

Physics AI is under Dashboard → Practice & experiments. Search by item title, type or ID, then choose up to eight specific records. Only selected excerpts and recent chat history accompany the question. The directory uses site-relative links. The reading room supports arXiv links and IDs, Atom searches and recent physics listings when the API is unavailable.

# Phys Notes v45

Run python manage.py migrate before serving the release. Keep your existing course_store and database. Study Studio lives inside owned platform folders. Link your saved work and select sources explicitly. Summaries, briefings, quizzes, cards, Q&A, guides and podcast scripts use your own Settings key. Generated outputs are private and persist in the folder until deleted. Removing a link or source does not purge past outputs. Text downloads include references. Listen uses browser speech synthesis with available voices, not an exported audio file. Excerpts are capped at 24,000 characters per item and 72,000 total, with up to 12 items. PDFs must have a text layer. For audio, video or scans add a transcript. Do not include confidential data or credentials in sources.

The Gunicorn config starts an automatic daily market refresh when MARKET_AUTO_REFRESH is enabled (default). Use JSEARCH_API_KEY, or the existing provider variables. One daily run requests one page per US search across 12 sectors, up to 12 requests per day in addition to board traffic. The loop checks every 30 minutes. UTC date locks in the database prevent duplicate runs across workers. Jobs show links from LinkedIn and Indeed. Daily counts are a sample of posting links, can overlap across categories, and do not measure total hiring. Successful daily JSearch reports stay in the database until explicitly removed. A failed batch preserves the previous sample. Set MARKET_AUTO_REFRESH=0 and schedule python manage.py refresh_market daily instead when there is no always-on web worker. To retry immediately use python manage.py refresh_market --force.

For Heroku use a shared persistent database across web and scheduled processes. Set PHYS_NOTES_DATABASE_URL to the PostgreSQL connection URL only after planning migration of existing SQLite data. Changing the URL does not copy existing records. Local SQLite remains the default. Do not commit database credentials. The offline HTML preview excludes account data, AI generation and live market results.

# Phys Notes v44

Run `python manage.py migrate` and keep course_store. Set DEBUG=0, stable SECRET_KEY, HOSTS and SITE_URL=https://www.phys-notes.com in production. Use persistent database storage and shared rate limiting before deploying multiple instances. Submit /sitemap.xml to Search Console. Public directories use /learn/, /llms.txt and /robots.txt. Search engines decide indexing and citations.

Keep PHYS_NOTES_VAULT_KEY stable and private. Generate it once for a new installation with `python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"`. Replacing it breaks existing secrets. Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and TWILIO_VERIFY_SERVICE_SID for SMS, with provider spend limits. Authenticator setup uses a time-based secret and a single-use recovery key. Staff with two-factor enabled must sign in on the main site before opening Studio. Disabling or recovering a factor requires re-enrollment.

Physics AI uses the user's OpenAI key and optional OPENAI_MODEL. It sends recent messages and excerpts from selected Django records. Private chat history remains in the platform database until deletion. Externally managed files and raw attachments are excluded. Support reports are public. Moderate via Studio. Configure JSEARCH_API_KEY for job searches. Resume matching uses browser PDF.js and keyword overlap, without OCR. The HTML preview cannot use live account or provider services.

# Phys Notes v43

Run `python manage.py migrate` on the destination database. Retain your existing course_store. Migration 0033 adds 160 original single-input graph investigations without replacing existing rows. Keep labs/migrations/catalog43.json alongside the migration. The default catalog now includes 260 labs. The searchable topic directory connects 507 related labels drawn from the Georgia State University HyperPhysics alphabetical index (https://hyperphysics.gsu.edu/hbase/indx.html). Tags describe related topics, including applications and prerequisites. Background resources are shared with related labs. The new mark is in phys-notes.svg.

# Phys Notes v42

Retain your existing course_store and run `python manage.py migrate` before serving traffic. Open Dashboard → Community → Physics Q&A to ask questions, reply, vote and report content. Use Django admin to review reports, hide or restore content, and lock or pin questions. The standalone preview uses fictional local discussions.

All 912 equations have distinct names and retain their IDs. Find Document Library under Practice & experiments and use the updated footer for site navigation. Sign-in preferences are managed in Settings.

Local .env email settings now load correctly. On Heroku set the SMTP environment variables directly and use a persistent SECRET_KEY and shared persistent database. Run `python manage.py check_email --connect` or use the Studio email connection test as a superuser. This checks the configured connection without sending mail. Verify delivery separately with a controlled account and review provider delivery logs.

# Phys Notes v41

Run `python manage.py migrate` before starting the new version. Retain your existing course_store. The Notes library shows only contributions explicitly listed by an active student. Existing legacy platform notes and their bookmarks stay outside the public app and Studio. Fresh installations start with no default notes. The standalone preview excludes all student contributions.

The dashboard groups Study plan, Scores by subject and Quiz history inside Study & review. Graphs, Homework tutor and Physics calculators are under Practice & experiments. The featured investigation rotates through the lab catalog by UTC calendar month on page load.

## Email troubleshooting

Use Django for email. The HTML preview cannot send messages. In production set the mail values as Heroku config vars. Local development also reads those keys from a project .env. Environment variables take precedence. Choose the SMTP settings supplied by your provider, for example

    EMAIL_HOST=smtp.example.org
    EMAIL_PORT=587
    EMAIL_USE_TLS=true
    EMAIL_USE_SSL=false
    EMAIL_HOST_USER=provider-username
    EMAIL_HOST_PASSWORD=provider-password
    DEFAULT_FROM_EMAIL=Phys Notes <notifications@phys-notes.com>
    SITE_URL=https://www.phys-notes.com

Use a sender accepted by the provider. For implicit SSL use 465, SSL true and TLS false. Deploy with DEBUG=0, a stable SECRET_KEY and persistent shared database storage for sessions and email challenges. The app defaults to localhost if no SMTP host is configured. It needs a working relay.

    python manage.py check_email
    python manage.py check_email --connect

The first command checks settings. The second opens the mail connection and authenticates if credentials are supplied. Neither sends mail. To run against a deployed Heroku app, prefix the command with heroku run and select the target app. To request a single test message, use python manage.py check_email --to your-address@example.org. A provider accepting mail does not guarantee inbox placement. Review provider events and spam folders if necessary. Search web logs for Phys Notes email failures. Notifications require the account's verified email and enabled topic. Verification codes expire after ten minutes and are independent of subscriptions. Personal-storage creations that bypass Django do not trigger server notifications.

# Phys Notes v40

Run `python manage.py migrate` before launch. This version adds private saved equation graphs and course annotations. Graphs store plot settings and parameters so the curve can be reconstructed. The graph menu is under Equations → My saved equation graphs. For non-scalar equations, enter a scalar expression in x. References point to related chapters in OpenStax University Physics on LibreTexts and are not citations for individual derivations.

Select text on a page in a course document that passes the existing 90% threshold. Save the highlight, optionally with a comment. Combine saved annotations across documents from the same course into an editable Notes draft and save it while enrolled. Clear the page search to see persistent highlights. Guests and the HTML preview use browser storage and download a combined text file. Combined notes exceeding the Notes limit are also exported as text. Account saves support 500 entries per course and 500 graphs. A selected personal storage provider takes precedence for highlights and graphs.

title-audit.csv lists the course catalog, modules and reader resources including transcripts and auxiliary files. Titles were reviewed programmatically using tables of contents, linked text, metadata, paired videos and available extracted document text. Filter Basis by Review for unresolved generic titles. The audit did not change progress keys or repackage the original MIT media. Retain the existing course_store or use the course synchronization instructions.

# Phys Notes v39 · Textbook Reader

Run `python manage.py migrate` for the page cache and per-account progress. Use Dashboard → Learning resources → Textbook Reader, or /#textbooks. The former #math route still works.

The included textbooks39.json snapshot contains three LibreTexts libraries, 36 subject shelves, 373 book or collection links and selected OpenStax material. This is a starter collection. Opening another section in Django pulls the original from the math, phys or chem LibreTexts host and caches eligible content. No LibreTexts API key is required. The server needs outbound HTTPS. Figures are remote and require network access. The standalone HTML preview only reads bundled material. If an import fails, follow Original source. The search covers titles in the local catalog, including sections discovered by the importer.

To prefetch more pages, schedule `python manage.py import_textbooks --limit 25` against the same persistent database. Use --root followed by the final 24-character reader URL ID for a particular book, or add --refresh to revisit previously checked pages. No scheduler is installed by this release. On Heroku use a persistent shared database for the cache and account data. The development SQLite database is ephemeral there. To generate a new shelf-only snapshot for review, use --index with a separate JSON output path. Keep the bundled snapshot for preloaded readings.

The included snapshot and HTML preview assume noncommercial educational use. They include material labeled BY-NC and BY-NC-SA. Set TEXTBOOK_ALLOW_NC=0 on Django to omit those bodies from responses. Do not publish the standalone preview or distribute the raw snapshot for commercial use without appropriate permission. Check individual licenses, third-party images and exceptions before publication. The importer filters on the page's attribution URL, which cannot detect all third-party exceptions. Each reading retains its attribution and source links. Reformatted readings retain their source licenses. Other content remains accessible by link.

Users can mark pages read, bookmark, highlight plain text, annotate, and open study tools. Highlights refer to the exact text and offset. An updated source can invalidate the highlight location while the quotation remains in the annotations list. Guest and preview history is browser-local. Signed-in readers use the active storage destination. Export to Notes creates an editable draft for signed-in readers. Guests can download text.

# Phys Notes v38 · Personal storage and compute

Run python manage.py migrate before starting Django. Open Settings → Storage & compute (#settings/connections). Browser storage is local to this browser profile and can be erased by clearing site data. For external services see companion/README.md. Each user runs their own companion. No provider credentials belong in the deployment.

Switching changes which private workspace opens on this device. Returning to platform storage restores the existing workspace. Use the separate copy action for Document Library files that fit. It copies current files, excluding sharing permissions and revision history. Other personal records remain at their original destination. Avoid simultaneous edits on multiple devices. Public work, course submissions and account records stay on the platform. Remote compute transfers notebooks for manual execution.

# Phys Notes 37 · Document Library

Back up your database, install requirements and run python manage.py migrate. Keep library_assets/ with the application. No Google, Microsoft or file storage API key is required. Open Dashboard → Learning resources → Document Library or /#documents.

The standalone HTML opens the library in a temporary browser session. Export or download files before refreshing. For durable storage, named users, private sharing, change detection and access checks, use Django with a persistent database. The supplied local configuration uses SQLite. Configure a persistent database before deploying to Heroku. Do not rely on a dyno's local disk for user files. Configure the reverse proxy and timeouts for your chosen upload limits.

## Files and folders

Drag files into a folder or choose Upload files. Search and sort the current folder. Use Actions to rename, download, move or delete. Empty a folder before deleting it. A deletion is permanent and also removes the stored original. Use the exact Phys Notes username to share a file or folder. The recipient can open Shared with me. Viewers can read and download. Editors can also save supported file edits. Only owners add and manage items and grants. The strongest access across all enclosing folders and direct grants applies. Moving an item changes inherited permissions. Removing a direct grant leaves inherited permissions in place. Previously downloaded copies cannot be recalled.

Files are stored in the Django database in 1 MiB blocks. The first saved upload and current edited version count against the owner's quota. Configurable environment variables LIBRARY_FILE_MB and LIBRARY_USER_MB default to 100 and 500 respectively. Use quotas appropriate to your database. The library validates supported extensions and checks PDF headers and Office containers. It does not include malware scanning. Add upload scanning before accepting untrusted public uploads. Media streaming supports byte ranges for seeking. Playback depends on the browser and codec.

## Editing

Save writes a new version. Export edits writes a local copy. Simultaneous changes are detected on save. This release does not offer live coauthoring. Download the original when advanced formatting matters.

* DOCX supports headings, text styles, lists, alignment, tables and printing. Imported document layout, headers, comments, tracked changes and complex formatting may change or be lost on export.
* XLSX supports multiple tabs, formulas and basic styling. The browser calculator covers basic arithmetic, cell references and single-range SUM, AVERAGE, MIN, MAX and COUNT. Use a full spreadsheet app to recalculate advanced formulas. Grid limits are 25,000 cells, 1,000 rows and 100 columns. CSV exports plain values. For Google Sheets, download as XLSX, edit and export here, then import the resulting file into Sheets. No live Google Drive sync.
* PDF annotation includes highlight, ink, text, rectangles, visual cover, rotation and deletion of pages. Annotations flatten into the PDF when saved. Visual cover is not secure redaction. Existing paragraph text cannot be reflowed. Encrypted or signed files should be handled separately.
* Older DOC and XLS files can be stored and downloaded. Convert them to DOCX or XLSX to edit. Browser text editors support TXT, Markdown, TSV, TeX and Python source.

Third-party browser libraries are packaged in library_assets with license notices. PDF.js 5.4.54, pdf-lib 1.17.1, ExcelJS 4.4.0, Mammoth 1.10.0, docx 9.5.1 and DOMPurify 3.3.1.

# Phys Notes 36

Install requirements, back up the database and run python manage.py migrate before starting the new application. No new API key is needed. Open Dashboard → Articles & research papers. Signed-in members can also open Saved readings from My profile.

arXiv queries use the Atom API. Default results include physics, quantum physics, astrophysics and computer science. Searching with terms, an arXiv identifier or an arXiv abstract link searches across subjects. Results are cached for 30 minutes. Use one shared Django cache across workers for API throttling. The default in-process cache only coordinates one process. For busy deployments coordinate all arXiv requests across processes according to https://info.arxiv.org/help/api/tou.html.

Phys.org search covers the local index built from the general, quantum, optics, particle and nuclear, general physics, and biophysics feeds. Opening Phys.org refreshes the index on demand. Optionally schedule python manage.py refresh_news hourly with a persistent shared database. Original titles, credits and links are retained. See https://phys.org/feeds/ for syndication terms.

The reader displays summaries and abstracts first. HTML text is imported only with a supported CC BY or CC0 license and readable body. Extraction omits figures and may flatten equations. Use the original for citation and precise notation. Source summaries are stable so existing selections keep their locations. Open a reading without full text and choose Annotate your own PDF to import a personal copy you can use. The existing browser PDF.js loader requires internet. Up to 15 MB, 200 pages and 500,000 text characters. No OCR. Only extracted text goes to the private library. Removing the reading deletes that user's annotations and private copy. Highlights cannot overlap.

The HTML preview has a local sample article. Live feeds, private uploads and persistent saves require Django.

# Phys Notes 35

Before opening signup, back up the database, install requirements, run python manage.py migrate and configure outbound email. Use a persistent database. Existing members keep username/password access. In Dashboard → Account settings they can confirm an existing address or add a new one with a code and their current password. Resolve duplicate legacy addresses before verification.

## Email delivery on Heroku

Set the following Config Vars using your mail provider's SMTP credentials and a verified sender.

    EMAIL_HOST=smtp.example.org
    EMAIL_PORT=587
    EMAIL_USE_TLS=1
    EMAIL_USE_SSL=0
    EMAIL_HOST_USER=your-provider-user
    EMAIL_HOST_PASSWORD=your-provider-secret
    DEFAULT_FROM_EMAIL=Phys Notes <notifications@phys-notes.com>
    SITE_URL=https://www.phys-notes.com

For implicit TLS on 465 set EMAIL_USE_SSL=1 and EMAIL_USE_TLS=0. Never commit credentials. Use DEBUG=0, HTTPS and a stable SECRET_KEY in production. The email backend defaults to Django SMTP. For local development only, set EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend to print messages to a private terminal. Do not use this setting in production.

New accounts must confirm the address before signup. Request the eight-digit code and use it in the same browser within ten minutes. Codes expire after five failed attempts. Resend after one minute. Login defaults to username and password. Switching sign-in methods requires the current password. Email-based methods require verification. Staff admin has separate Django authentication. Keep access to the verified mailbox when using email codes.

Activity notifications are enabled by default and can be controlled separately. Welcome and verification codes are independent. Only new server records send activity emails. Browser-only graph saves and changes to existing documents do not. Notifications run synchronously after commit with no retry queue. Monitor delivery and provider bounces. The IP request throttle uses Django cache (per process by default). Use a shared cache and upstream request limits for multi-worker deployments.

Smoke test with a mailbox you control after SMTP setup. Request a signup code, complete signup, confirm welcome delivery, enroll in a course, save and edit a workbook, then disable that category and create another workbook. Confirm inbox delivery before switching sign-in methods.

# Phys Notes 34

Install dependencies with python -m pip install -r requirements.txt and run python manage.py migrate. Use a persistent database and HTTPS, with DEBUG=0 in production. The Django app now ignores OPENAI_API_KEY. Remove the old shared credential from your environment.

Generate a unique encryption key once on a trusted machine.

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

Set PHYS_NOTES_VAULT_KEY to this output in Heroku Settings → Config Vars or the server process environment. Keep the same value across workers and deployments. Back it up separately from the database. Changing or losing it makes stored API keys unreadable. Never put it in the HTML, repository or a shared file. Without this variable, online solving and new key storage are unavailable. No site-wide OpenAI key is needed.

Students use Dashboard → Account settings or their header username to save, replace or remove a key, add a picture and update contact information. Saving a key checks its format. The first online request checks provider access. Contact information stays private. A photo follows profile visibility. Personal keys are decrypted on the server for requests. Ensure that request bodies and authorization headers are excluded from logs. Review the privacy policy before enabling uploads.

Dashboard → Learning resources now includes Graphs and Homework tutor. The course catalog features nine illustrated subject certificates. Each links to its own overview and three component courses.

# Phys Notes 33

All 89 courses support three independent credentials. The course overview links to modules, two suggested career pathways and a companion textbook. Migration 0022 adds 43 books. WorldCat links search for library holdings. The recommendations are not an official MIT reading list.

Completion requires all materials, assigned simulation finals and a completed attempt on every knowledge check. Proficiency also requires a best-score average of 80% across modules and all mapped submissions, with independent practice if no problem sets are assigned. Use the outstanding assignment links under Certificates to create linked work. Earlier unlinked submissions remain saved and do not automatically count. Mastery adds a research or computational report scored by staff under Django admin > Capstones. Mark Reviewed after scoring question and method, analysis and evidence, and interpretation and limitations from 0 to 4 each. Passing score is 9/12. Each of nine subject certificates is issued automatically after proficiency in its three courses. Manage visibility from the first course of the group.

Historical release notes follow. Current credential rules above supersede older eligibility requirements.

Run python manage.py migrate before starting Django. Keep your existing database and make a backup before upgrading. Run python manage.py restore_ocw ~/Desktop/mit_courses to make PDFs available locally. The download excludes original OCW archives. Original PDFs fall back to MIT when not restored. Low-coverage PowerPoint slides open in the online Microsoft document viewer using public MIT links. External viewing requires internet and host permission.

Courses use the existing lab final quiz submission as completion, including previous attempts. One attempt counts in all modules assigning the same lab. No score minimum is applied. Existing issued certificates remain intact. See Module-labs.json for the assignments. Automatically inferred titles and lab associations should be reviewed before formal use.

Under My profile, publish your profile and individually select courses to show. Course cards show completed module counts. Publish individual work samples in Portfolio. Hiding a course leaves independently published items visible. Making the profile private removes course sharing.

Document coverage is an estimate. For PDFs, compare recovered printable character frequencies by page to an independent PDFKit extraction after Unicode normalization. Use the intersection divided by the larger character count, averaged across pages. Sparse pages with fewer than 12 letters or replacement/private-use characters are scored zero. Slide text is compared to the XML text runs. Only scores of at least 90% use the native text reader. This measures coverage, not reading order or equation accuracy. Two HTML exam indexes mislabeled as PDFs link to the exams page. See document-scores.json for the inventory.

# Phys Notes 31

Modules now group assigned resources by Readings, Videos and Assignments. Related lectures are optional. Original progress keys and course enrollment records are unchanged. To update a v30 installation replace index.html only. No database migration is needed for this update.

# Phys Notes 30

Open /#courses and select a lesson or use Resources. The course reader loads extracted pages directly from readings30. The scans30 directory contains page images for sparse or image-based source pages. Both directories and readers are required for the complete Django experience. No extraction service or API key is needed for reading. Use the setup below to run Django. Restoring original PDFs is optional and improves the equation and diagram comparison view.

Reading-inventory.json lists resource counts by edition, including repeat references to shared materials. Text extraction can lose subscripts, columns and figures. The two mislabeled quiz PDFs in 8.022 supplied an HTML exam index and are linked back to MIT. Hosted lecture streams require internet and permission to embed. Use Switch player or the source link when playback is unavailable. Transcripts are supplied where available.

The standalone preview uses gzip decompression in current browsers to open course content locally. It excludes scan images and original PDFs. Serve over HTTP for video providers that require a referring site. For authenticated use, run Django.

# Phys Notes 29

Open /#courses for the redesigned catalog and classroom. The standalone HTML starts on Courses. Sign in through Django for My learning, course progress, assignments, discussions and certificates. Within a module, open an assigned material to navigate adjacent lessons and mark it complete. Resource library items outside the assignment list do not change progress.

## Tools and content

Use the setup below. Run restore_ocw against your original MIT course folder for reliable inline PDFs. Source links remain for other installations. Video streams require internet and embedding permission. Readers include extracted transcript and slide text where available and PDF excerpts from up to three opening pages. Check automatically generated passage questions before graded use. Open Trivia DB science, computer and mathematics seed data in trivia28.json and live matching questions are from https://opentdb.com/ under CC BY-SA 4.0 https://creativecommons.org/licenses/by-sa/4.0/ with HTML entities decoded and options shuffled.

The graphing calculator supports explicit functions of x, radians or degrees, a parameter slider, and numeric pairs. Enter multiplication as * for clarity. One chart can be recalled per browser tab. The tutor handles basic arithmetic, simple linear and standard-form quadratic examples and plots locally. Other requests including attachments require authenticated Django and a personal OpenAI key. The HTML preview is for local browsing. It has no server-side grading or hosted tutor.

## Setup

Run inside the unzipped project with Python 3.12 or newer.

    python -m pip install -r requirements.txt
    python manage.py migrate
    python manage.py runserver

Visit http://127.0.0.1:8000/#courses and create an account. Use #graphs and #ask for the new tools. See OCW-IMPORT.json for the inventory by edition. 89 local OCW ZIPs were indexed. Course text and resource metadata are included. Original packages, local user data and binary assets are excluded. Reader links fall back to MIT without the files. Restore locally on persistent storage with

    python manage.py restore_ocw ~/Desktop/mit_courses

Course order and task matching are heuristic. The six matching certificate tracks retain their custom checks. All editions now support certificates. Review course mappings, especially attachments and handouts, before assigning to a class. Existing v26 progress is positional and should be backed up before switching catalogs. Self-reported completion is for study guidance only.

Homework tutor uses the signed-in learner’s own OpenAI key and optional TUTOR_MODEL (default gpt-4.1-mini). Requests send recent text and the current upload to OpenAI. No key is included. Only enable after configuring billing, quotas and student data policies. Chat is transient. Review generated answers. The development throttle is per process. For production set DEBUG=0, SECRET_KEY and HOSTS and provision persistent database and course storage. Default SQLite is local only. Run migrations before serving. No live deployment included.

Observations are private by default. Save notes and finish a final quiz to see shared copies. Withdraw removes your copy. Discussion is visible to enrolled users. Graph recall uses session storage. Inserted charts are saved inside the parent document. Python embeds are linked code previews in private notebook and report views. Use the workbook link to execute code.

Course text adapted from MIT OpenCourseWare https://ocw.mit.edu/ under CC BY-NC-SA 4.0 https://creativecommons.org/licenses/by-nc-sa/4.0/ except where otherwise indicated. See course readers and inventory for authors and sources. Phys Notes independently reorganizes lessons and adds ISLE prompts. No MIT credits or endorsement.



# Phys Notes 25

Run the Django application for multi-user résumé reviews, private file storage and authenticated Wolfram|Alpha access. Phys-Notes-v25.html is a standalone preview.

## Version 24

Install the updated requirements with python -m pip install -r requirements.txt and restart Django. Use the configuration below for the provider that issued your key. From the same environment as Django, run python manage.py check_jsearch. It performs a search (up to two API requests) and only prints a safe status or match count. No migration from version 23.

For certificate failures check the server trust store and any HTTPS proxy. For dns or connection errors check outbound access to jsearch.p.rapidapi.com or api.openwebninja.com. For unauthorized or subscription errors check the selected provider, subscription and key. Quota indicates provider limits. The site caches failures for one minute. A successful zero count means no direct LinkedIn or Indeed application URLs were found.

## Version 23

Use Django for live data. Put these settings in your server environment or a private .env beside manage.py and restart Django. Never commit the file. Environment variables override the local file.

    JSEARCH_PROVIDER=rapidapi
    JSEARCH_API_KEY=replace_with_your_key

For a direct OpenWeb Ninja subscription use openwebninja instead of rapidapi. /openings/ reports missing configuration, rejected credentials, subscription errors, rate limits and empty results separately. A second query runs when no eligible links appear, potentially consuming a second request. No database changes from v22.

Articles reads https://phys.org/rss-feed/ and https://rss.arxiv.org/rss/cs. Results are cached. Equation references retain attribution without Wikipedia links.

## Version 21

Open /#features for the animated feature directory. Public profiles use /in/username. Route both phys-notes.com and www.phys-notes.com to Django with HTTPS. Private and inactive profiles return 404. Profile links accept HTTPS GitHub, LinkedIn, personal and project URLs. No new migration from v20.

## Version 20

Run `python manage.py migrate` after backing up your database. Migration 0018 adds 16 books without replacing existing affiliate links. The default collection now contains 32 books and 17 career pathways. New engineering pathways reuse the animated workspace illustrations.

The dashboard now lists Python workbooks, Practice problem sets and Lab notebook under Practice & experiments. Start a new entry inside Lab notebook. College notes is now Notes. URLs and saved data retain their original identifiers.

## Version 19

Back up the database and run `python manage.py migrate`. Portfolio publishing is limited to previously saved homework, lab notebooks and college notes. Upload documents in Homework or My college notes. Professional sections support up to 20 entries each.

My college notes supports LaTeX plus one optional PDF or DOCX up to 5 MB. Add private resource links while creating a note or select Edit private links later. Share in community library publishes the entire note and attachment independently of profile visibility. Remove it there separately. The community library is public. Linked coursework stays private. Use the Django site for these features.

## Version 18 (profile upload workflow superseded by version 19)

Back up the database and run `python manage.py migrate` to apply 0016_portfolio_files. Existing attachments remain private. This release supersedes earlier text-only portfolio guidance.

My profile → Portfolio accepts homework PDFs and college notes in PDF or DOCX format, up to 5 MB. Upload saves a private draft. Publish your profile first, then publish individual notes or select Include for a homework PDF or experimental data before publishing the work. A published homework PDF is a copy. Updating a publication without selecting its attachment removes the public attachment. Notes are shared in full. Going private withdraws all publications. Copies already downloaded cannot be revoked. Upload validation is basic. Configure malware scanning and quotas before opening uploads to the public.

Saved labs open in a notebook reader with an Edit link. One CSV, TSV or TXT file up to 45 KB appears at the end with its table, original text and a plot when numeric pairs are present. The public reader includes the file only when shared.

Dashboard → Physics calculators provides 24 magnitude-based formula tools with SI conversions and 100 lab models. Unit selection changes the interpretation of the entered number. Choose the result unit independently.

## Version 17

No schema change from version 16. Open Dashboard → Homework. Use Linked resources to search physics labs, saved computing notebooks, college notes, personal notes and earlier homework. Choose Link resource and save the problem set. Use × and save again to remove a link. The limit is 40 references per problem set. The practice topic controls problem generation independently.

Links open in new tabs and point to the latest saved version. They are private and excluded from profile publications. A missing or inaccessible reference is dropped on the next save. The standalone preview uses browser storage and the bundled public catalog. Personal notes require Django.

## Version 16

No schema change from v15. Dashboard → Physics calculators searches the same models used by the labs. Each lab opens its matching calculator. Career scenes honor reduced motion. Mentors includes the APS mentee and volunteer links. The research tracker has been retired. Existing records are preserved.

Run the Django server with outbound HTTPS enabled. Live feeds refresh on page visits after the cache expires. In a multi-worker deployment configure a shared Django cache to limit API usage. Feed outages can show cached data for up to a day. The HTML preview has no live backend.

* /articles/ pulls RSS from phys.org every ten minutes . Open #articles to read summaries.
* /opportunities/ reads INSPIRE research listings every 30 minutes. #research also includes graduate and internship programs.
* /openings/ uses JSearch via RapidAPI results for U.S. physics roles. Set JSEARCH_API_KEY in the server environment and restart Django. Check provider usage limits and costs. Only results with descriptions and direct LinkedIn or Indeed application URLs appear. Coverage depends on search results. Without credentials #board offers direct searches only. Results are cached for 30 minutes. Market trends is a separate statistical dataset.
* Verify each endpoint on the host with internet access. Look for nonempty items and status ok (or stale false for articles).

## Version 15

Back up the database and run `python manage.py migrate` before starting Django. For older installations read the upgrade warning below first. Keep the source archive private because college.json includes the original notes index.

Open Dashboard → My Profile to publish your background, volunteer as a mentor or indicate interest in mentorship. People supports following public profiles. Mentors lists volunteers. Requests and responses stay between participants. Publishing homework or a lab shares a snapshot of the selected text. Review it for personal information before publishing. Changes require republishing. Attached documents and tutor feedback stay private. Making the profile private removes its publications.

My College Notes accepts LaTeX text or one PDF or DOCX up to 5 MB per entry. Files require owner authentication. Apply the same scanning and quota precautions as for homework. Shared features require Django.

The lab notebook uses ruled pages in both themes. HyperPhysics loads on demand. Calculators run locally.

## Upgrade from version 13 or earlier

Back up the database before running python manage.py migrate. Migration 0014 removes the former appointment, schedule and calendar-removal tables, including their stored history and credentials. Export any old records you need first. Historical migration files remain for upgrades. External events, accounts and subscriptions are unchanged. Remove obsolete environment secrets, webhook subscriptions and scheduled jobs from your deployment.

## Reviews and problem sets

Dashboard → Résumé review supports invitation-only or community access. Invitations appear in the recipient’s dashboard under their exact username. Signed-in eligible members can download PDFs. Only the owner sees the feedback thread. Closing a review or reaching 10 comments stops reviewer access. Copies already downloaded cannot be revoked. Delete a review to remove the stored document and comments.

Dashboard → Homework supports lab-specific and general sets. Attach one PDF up to 5 MB and save it to your profile. PDF.js loads from cdnjs to extract up to 30 pages or 30,000 characters locally. Check math and spacing. For scans, type or paste the question. Select a passage or choose a problem in the initial guide. Only the reviewed question (up to 900 characters) is sent to Wolfram|Alpha on explicit request. Short Answers is a computational check. The study plan is generated locally. Standalone previews retain edited text locally but do not save the PDF itself.

PDF attachments are stored in the Django database and downloaded through authenticated views. Format checks are basic, with no malware scanning. Add upload scanning and storage quotas before opening uploads to an unrestricted audience.

## Version 13

Dashboard → Equation library opens a static reference compiled from the 11 subject lists and two general equation articles linked by https://en.wikipedia.org/wiki/Lists_of_physics_equations. The general notation glossary is not a separate equation source. The catalog extracts 912 displayed relations and table entries. It includes repeated occurrences, inequalities and grouped systems. Entries use nearby table or section labels. It is not an independently verified enumeration of every equation, prose definition or variant.

Formula notation adapted from Wikipedia contributors under CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Credits are available on the About page. Changes include notation cleanup, formula extraction, grouped relations and expanded labels from table headers. The adapted formula collection is distributed under that license. See sources13 and atlas13 in index.html for source mappings. Unsupported TeX may appear in source form.

134 reference entries support direct numerical evaluation. Others offer related simulations and measurement comparisons, with term balance controls on selected expressions. A related lab can demonstrate a different model in the same area. Enter consistent units and constants. The lab calculators tab retains the 100 interactive lab models. The checks cover rendering logic and representative calculations, not independent scientific validation of every formula.

Math for physics offers embedded readings and problem links. External sites can restrict framing. Use Open LibreTexts when an iframe is unavailable. No schema changes from version 12.

## Version 12

Ask tutor opens the floating panel on student pages. Minimize with the minus button or Escape. The conversation stays in memory during navigation and clears on account changes or reload. Save individual replies and reopen them in Saved responses or from Dashboard. The Django site requires sign-in for profile storage. The standalone preview uses shared browser storage.

Choose a lab for local hints and equations or type a short prompt such as “Explain this model” or “Show me an example”. Other queries use the configured Wolfram|Alpha Short Answers API. The standalone version provides an external link instead. Use homework copies selected text from Problems, falling back to the first problem. Review it before asking. Add to homework appends the response to Feedback & corrections. Save your homework separately. No new migration is needed from version 11.

## Version 11

Dashboard brings together the extra tools, library, courses, career and research pages, and staff Studio access. Start a private experiment with Dashboard → Create a lab. Type or choose a concept and optionally link a simulation. One UTF-8 CSV, TSV or TXT attachment up to 45 KB is saved as text per experiment. The document including escaped data has a 60,000-character limit. The preview shows the first eight rows and plots numeric pairs from columns one and two in file order. Full stored text can be downloaded separately. Save before navigating.

For homework and experiments, enter $x^2$ or $$E=mc^2$$ or use the toolbar. KaTeX requires access to jsDelivr. Print formatted report for a typeset PDF through the browser print dialog. Direct PDF download preserves the plain LaTeX source. The 24 mathematics lessons include original summaries, linked labs and external Mathematics LibreTexts readings.

The Python notebook shares state between code cells, with separate text cells and per-cell plots. Run all after opening saved work. Stop and restart clears Python memory. Saved work preserves cell order and source only. Exported .ipynb files include a Matplotlib helper. Install Matplotlib and any imported packages when running locally. The site also accepts saved single scripts from version 10. No new schema changes are required from version 10.

## Workspace setup

Back up db.sqlite3 and run python manage.py migrate to add StudyEntry. Set WOLFRAM_APP_ID in the server environment to an AppID enabled for the Wolfram|Alpha Short Answers API. Restart the application after configuration. See https://products.wolframalpha.com/short-answers-api/documentation/ for enrollment. Signed-in learners explicitly submit one question at a time. Only the query and the server credential are sent. The tutor uses staged prompts from each lesson and a numerical prediction check. It does not grade prose. Without credentials, use the direct external query link. The preview stores personal work in browser storage and has no account isolation.

Open Dashboard for practice history and study plans. Old records keep their previous result. Timing measures elapsed quiz time, including pauses. Scores are student-side self-assessments. The guided map groups labs by subject. Equations calculate the output from the model input using its supported range. Choose Open in notebook after recording lab trials. Save documents before navigating away. Homework and reports export as PDF. Dashboard reports and applications export as text.

The computing lab downloads Pyodide 0.27.7 and supported packages from cdn.jsdelivr.net into a sandboxed frame on demand. Use trusted scripts only. Stop removes the frame. Download Python files for local work. The online research and program listings link to external resources, with deadlines when supplied. The server archive contains private Notion references and should not be publicly hosted as a download.

## Investigation and video resources

65 labs load PhET in-place via HTML5 or legacy CheerpJ frames. Internet access and a compatible browser are required. Noncommercial use is assumed. Review https://phet.colorado.edu/en/licensing/ before enabling affiliate, advertising or other commercial uses.

Each launch lab has two selected YouTube videos after the reading. External media requires internet access. Use the direct YouTube link if playback is restricted. Video selections and PhET activities are maintained in the films and experiments dictionaries in index.html, keyed by lab slug. Custom labs without selections show a topic search. Thumbnails are requested from YouTube on scroll and the player loads on click.

## Student features

Run python manage.py migrate before upgrading. Start Here (#start) connects beginners to guided lab and note sequences. The job board (#board) is independent of Market trends (#jobs). Theme preferences stay on the device. Account bookmarks persist in Django. Offline bookmarks stay in the browser. Individual note URLs use #note/ID and enforce visibility through the catalog. PDF exports render the visible note as page images and exclude external attachments.

Production defaults to https://www.phys-notes.com with DEBUG=0. Configure DNS, TLS, SECRET_KEY and the external services before launch. Keep this source archive private because college.json contains private source references.

## Launch edition
A fresh database has 100 labs (51 undergraduate, 32 advanced undergraduate, 17 graduate). The upgrade appends 68 equation-based interactive graphs without replacing existing lessons. Custom additions or removals change the final count. Keep launch.txt, launch_sources.json and launch_quotes.json alongside the existing seed files for fresh installations. The offline file is a snapshot of the public catalog. Open #about to see Jose’s background, selected portfolio work, peer reviews and external links. Old #creator links still work.

All labs have trial recording. Enter an exact input or adjust the slider, click Record trial, then export CSV for spreadsheet analysis. The table measures changes relative to the previous reading and resets on navigation. For the new labs the input x uses the units on the axis. Trigonometric functions take radians internally. The worked calculation converts degrees as needed. Keep problem answers synchronized when editing formulas. Selected source excerpts are credited on the corresponding lesson. Other chapters open in the LibreTexts reader with original explanations on the page.

## Install or upgrade
Back up any previous database. Keep your existing db.sqlite3 in the fieldwork folder. From that folder use Python 3.11–3.14.

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python manage.py migrate
    python manage.py test
    python manage.py createsuperuser
    python manage.py runserver

Skip createsuperuser if you have one. Visit http://127.0.0.1:8000/admin/ and http://127.0.0.1:8000/. Set a stable private SECRET_KEY before starting the server. Windows users can activate with .venv\Scripts\activate.

## Careers dashboard and background updates
Use the Physics jobs tab at /#jobs. In development visiting the page starts a background refresh when due. For continuous refresh even without visitors, run one separate worker alongside the website with the same database and environment.

    python manage.py refresh_market --watch

For production set MARKET_AUTO_REFRESH=0 on the website if running the worker. Alternatively run python manage.py refresh_market via a scheduler every 15 minutes. A one-off check with --force ignores freshness thresholds. Do not run duplicate workers. Outbound HTTPS to employer boards, BLS and arXiv is required. arXiv requests are spaced at least 3.2 seconds apart. Initial population can take several minutes. No job board API key is required.

The worker checks nine Greenhouse boards hourly, eight arXiv category pages every 12 hours, and BLS daily. The AIP survey is a fixed graduate cohort report. The data model keeps one snapshot per UTC day for 90 days. Up to 30 comparable observations are used, and the most recent seven are charted. Day comparisons require records for every currently reporting board. Listings older than 24 hours are excluded from current counts. With no recent boards, the clearly dated reference sample is shown instead. Each research category shows its actual recent posting window. Counts can include revisions and cross-listed articles. This is a sample of technical hiring, not a comprehensive labor-market survey.

## Textbook and assessment workflow
Each seeded investigation has an immediate prediction check, a textbook section and a second assessment. The native reading includes a short quotation from a linked Physics LibreTexts page, original discussion, a formula and a worked example. Expand the full reader to load the publisher-hosted chapter in an iframe. This requires internet access and may be blocked by the publisher or browser. The direct link remains available. Source pages retain their own licenses. See excerpts.json for page-specific credits. The other notes and equation explanations are distinct from the quoted lines.

Each lab offers a three-question investigation quiz and a five-question reading quiz. Under section 08, enter any whole number from 10 to 100 and choose Generate mini-exam. Each attempt shuffles questions and choices independently. Topic matches come from Open Trivia DB (https://opentdb.com/, CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/). The Django endpoint /trivia/<slug>/ caches up to 2,000 science questions for 24 hours per cache and tries another batch at most once a minute. No student data is sent. Matching uses keywords and may occasionally return tangential questions. When matches are sparse or offline, the page uses Studio questions and randomized model calculations. Long exams reuse problem types with different settings. Questions may recur across attempts.

Use Studio → Physics to edit concepts and numeric exercises. Numeric grading allows 1% relative error and requires exact zero for a zero target. The latest score is saved to the signed-in notebook. Download the detailed PDF or print the review before leaving the page or starting another attempt. Full answer sheets are temporary. Browser grading is intended for practice. Previous scores remain readable.

## Publish material

A lab needs a unique lowercase slug. Pick a built-in simulation, or supply a custom function in x with axis labels, units and finite bounds. Set lower < initial < upper. The formula editor supports real numbers, pi, +, -, *, /, **, parentheses, sin, cos, asin, atan, exp, log, sqrt, abs. Example: 0.5*9.81*x**2. The graph samples the domain, so avoid singularities. Built-in animations keep their own ranges, equations and units. Editing their drawing code still requires JavaScript. The custom graph overrides any selected animation. The second quiz question can be computed or manually supplied. The homepage uses the orbit lab as its featured investigation.

All 32 original labs include original explanatory text, examples, inquiry prompts and reading links to Physics LibreTexts. Some links provide background or an analogy, especially the resonance and laser cooling labs. These are independent educational exercises. The example ISLE cycle links to Rutgers and https://www.islephysics.net/. Public study guides are editable and the private index has 67 initial entries.

Books → select a title → Affiliate link. Paste an approved HTTPS partner URL with your tracking ID. A sponsorship label and disclosure appear alongside the standard OpenStax or WorldCat link. No tracking IDs were prefilled. Check your program’s required disclosure language before publication.

## Deployment
Use a production WSGI server targeting wsgi:application, DEBUG=0, a private SECRET_KEY, HOSTS as comma-separated domains, HTTPS, login and upload rate limits, protected backups and python manage.py check --deploy. Run python manage.py collectstatic and serve STATIC_ROOT at /static/. Never serve the source directory. Review privacy, access and student data retention before public use. Offline account data does not sync. Quiz results are formative.
 
