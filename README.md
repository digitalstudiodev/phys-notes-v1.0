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
Use Studio → Physics or College notes. Text tools insert simple formatting, headings, lists and inline formulas. The adjacent interactive preview is local to your draft. Save to publish. Private notes are superuser-only. Original Notion materials stay in Notion. Never distribute the source ZIP publicly because college.json contains your private index.

A lab needs a unique lowercase slug. Pick a built-in simulation, or supply a custom function in x with axis labels, units and finite bounds. Set lower < initial < upper. The formula editor supports real numbers, pi, +, -, *, /, **, parentheses, sin, cos, asin, atan, exp, log, sqrt, abs. Example: 0.5*9.81*x**2. The graph samples the domain, so avoid singularities. Built-in animations keep their own ranges, equations and units. Editing their drawing code still requires JavaScript. The custom graph overrides any selected animation. The second quiz question can be computed or manually supplied. The homepage uses the orbit lab as its featured investigation.

All 32 original labs include original explanatory text, examples, inquiry prompts and reading links to Physics LibreTexts. Some links provide background or an analogy, especially the resonance and laser cooling labs. These are independent educational exercises. The example ISLE cycle links to Rutgers and https://www.islephysics.net/. Public study guides are editable and the private index has 67 initial entries.

Books → select a title → Affiliate link. Paste an approved HTTPS partner URL with your tracking ID. A sponsorship label and disclosure appear alongside the standard OpenStax or WorldCat link. No tracking IDs were prefilled. Check your program’s required disclosure language before publication.

## Deployment
Use a production WSGI server targeting wsgi:application, DEBUG=0, a private SECRET_KEY, HOSTS as comma-separated domains, HTTPS, login and upload rate limits, protected backups and python manage.py check --deploy. Run python manage.py collectstatic and serve STATIC_ROOT at /static/. Never serve the source directory. Review privacy, access and student data retention before public use. Offline account data does not sync. Quiz results are formative.
 
