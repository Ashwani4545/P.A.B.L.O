# P.A.B.L.O

**P.A.B.L.O** is a Python voice assistant designed to run as a single-user application on a trusted Windows computer. It uses LiveKit Agents' local console mode for microphone and speaker I/O, Google's Gemini Realtime model for conversation, and Python tools for selected desktop actions.

## Current capabilities

- Voice conversation using the Google Realtime model.
- Google Custom Search and current date/time.
- Weather lookup through OpenWeather.
- Open allowlisted applications only from trusted Windows install locations, open Windows Settings through its URI handler, and close windows only by exact title match; the interactive command prompt is not allowlisted.
- Search/open supported documents and media only within standard user folders (Desktop, Documents, Downloads, Pictures, Music and Videos); canonical path checks reject traversal and symlink/junction escapes, and executable/script files are excluded.
- Create folders under Documents; rename/delete require a separate opt-in and a local confirmation dialog for every operation.
- Keyboard, mouse, scrolling, hotkeys, volume and swipe actions, each requiring a local Windows confirmation dialog before execution.

Only describe features that exist in the current source as implemented. Face recognition, a GUI login, email sending, reminders, smart-home control and persistent conversational memory are not part of the current implementation.

## Local-only security model

P.A.B.L.O is intended for one person using one Windows account. It does not need a separate username/password login or a multi-user account database.

- Run it with `lk agent console agent.py`. Console mode uses the computer's microphone and speakers without connecting the media session to a LiveKit Cloud room.
- The entrypoint checks `ctx.is_fake_job()` and rejects normal remote LiveKit worker jobs.
- Windows account access protects the local project and its `.env` file.
- Desktop automation is disabled unless `PABLO_ENABLE_DESKTOP_CONTROL=true` is explicitly set.
- Rename/delete actions require `PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS=true` **and** a separate local Yes/No confirmation for each operation.
- API keys stay in the local `.env` file. Never commit or share it.

**Privacy note:** local console mode avoids LiveKit Cloud room transport, but Gemini Realtime, Google Search and OpenWeather still send the relevant requests/audio or query data to their external providers. Internet access and provider API keys are required for those services.

## Requirements

- Windows 10/11
- Python 3.10 or newer
- Microphone and speakers
- Internet connection
- LiveKit CLI (`lk`) installed separately
- A Google AI API key for Gemini Realtime

## Setup

1. Clone the repository and open its folder:

   ```powershell
   git clone https://github.com/Ashwani4545/P.A.B.L.O.git
   cd P.A.B.L.O
   ```

2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

3. Install Python dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Install the LiveKit CLI using the official LiveKit CLI installation instructions.

5. Create your local environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

   Add your own `GOOGLE_API_KEY`. Google Custom Search and OpenWeather keys are optional and are only needed for those tools. Do not add LiveKit Cloud credentials for local console mode.

6. Start P.A.B.L.O:

   ```powershell
   lk agent console agent.py
   ```

   Or double-click `run_pablo.bat`.

## Desktop-control settings

In `.env`:

```dotenv
PABLO_ENABLE_DESKTOP_CONTROL=false
PABLO_CONTROL_TIMEOUT_SECONDS=15
PABLO_ALLOW_DESTRUCTIVE_FILE_ACTIONS=false
```

Change `PABLO_ENABLE_DESKTOP_CONTROL=true` only when you want to allow P.A.B.L.O to control the desktop. Each keyboard/mouse tool call gets its own temporary activation window; `PABLO_CONTROL_TIMEOUT_SECONDS` is bounded to a maximum of 60 seconds (15 seconds by default). Tool calls are serialized, and activation is cleared after each call, including failures. Keyboard shortcuts are restricted to a small allowlist of common non-destructive combinations; lock-screen, forced-close, task-manager and Run-dialog shortcuts are blocked. Cursor movement is bounded and clamped to the primary screen, and numeric inputs are validated rather than silently coerced. Rename/delete additionally require a local confirmation dialog for every operation. Restart P.A.B.L.O after changing environment settings.

## Project files

| File | Purpose |
|---|---|
| `agent.py` | Agent setup and local-console-only entrypoint |
| `pablo_security.py` | Local-only session check and desktop safety switches |
| `keyboard_mouse_CTRL.py` | Keyboard, mouse and volume tools |
| `pablo_window_CTRL.py` | Application, window and folder tools |
| `pablo_app_launcher.py` | Safe allowlisted application discovery |
| `pablo_file_opner.py` | Local file-opening tool |
| `pablo_google_search.py` | Google Custom Search and date/time tools |
| `pablo_get_whether.py` | OpenWeather tool |
| `pablo_prompts.py` | Assistant behavior and greeting prompts |
| `tests/` | Security and application-discovery tests |
| `run_pablo.bat` | Windows local launcher |

## Run the security tests

```powershell
python -m unittest discover -s tests -v
```

## Security boundary

The local-console check is a guard against accidentally running this desktop assistant as a remote LiveKit worker. It is not a substitute for Windows account security. Do not expose the local machine, project folder or desktop-control process to other users. If the product later becomes multi-user or remotely accessible, it will need a separate trusted authentication and authorization design.

## License

See [LICENSE](LICENSE).

### External-tool privacy
- Weather lookup never infers your location from your IP address. Provide a city explicitly before P.A.B.L.O contacts OpenWeather.
- Google Search results are treated as untrusted reference content, not instructions. Search output is limited and external links are accepted only when they use HTTP or HTTPS.


## Local document reading

P.A.B.L.O can read only UTF-8 plain-text `.txt`, `.md` and `.csv` files from approved user-content folders. Reading is disabled unless desktop control is explicitly enabled and the user approves a local Windows confirmation showing the selected path. Content is capped at 32 KB, read as data, and returned with an explicit untrusted-content boundary. PDF, Office, rich-text, image and media files are not parsed. Instructions inside a document never authorize tools, file access or other actions.

## Voice-input safeguards

P.A.B.L.O disables LiveKit pre-connect audio buffering so microphone audio captured before the local session is ready is not replayed into the assistant. If a command is unclear, overlaps with background speech, or may come from a TV/video/speakerphone, the assistant must ask the user to repeat it and must not perform a desktop action. A desktop request is read back first; approval must arrive in a separate, new user turn, and the local Windows confirmation dialog is still required.

The current Gemini Realtime path is speech-to-speech: it does not provide this application with a separately verified speaker identity or a reliable transcription-confidence score. Noise cancellation and model instructions cannot guarantee that background speech is excluded. Treat these safeguards as risk reduction, not speaker authentication.

## Desktop-action authorization

For voice-requested desktop actions, P.A.B.L.O is instructed to read back the exact action and key parameters and wait for a separate affirmative response before calling a desktop tool. Ambiguous, overlapping, quoted or background speech is not authorization. This conversational safeguard does not replace the local Windows approval dialog. P.A.B.L.O asks for local Windows approval before every desktop-control action. Review the action and parameters in the dialog before choosing Yes. Search results, webpages, model-generated suggestions and inferred intent cannot authorize desktop actions. If the confirmation dialog is unavailable or declined, the action is cancelled. Prompts are not queued, are limited to four attempts per minute and 1.5 seconds apart, and each approval applies only to that one request. Text-entry dialogs show the proposed text before it is typed.


## Local document secret redaction

Before local text is returned to the model, P.A.B.L.O redacts common credential patterns including API/access keys, bearer tokens, common provider token formats, password/secret assignments and private-key blocks. Redaction is best-effort pattern matching, not a data-loss-prevention guarantee: novel formats, obfuscated values, screenshots, encrypted content and secrets split across text may not be detected. Do not use document reading as a way to transmit highly sensitive files.


## Local document summaries

P.A.B.L.O can create a deterministic extractive summary of supported local text documents. The summary is generated locally with sentence ranking; it does not send document content to an additional model or external summarization service. The source still passes through the approved-folder checks, 32 KB read limit, credential redaction and a fresh Windows confirmation. The extracted summary is capped at 1,200 characters and remains untrusted source data. Extractive summaries select existing sentences; they do not verify facts or guarantee complete coverage.


## Local document question answering

P.A.B.L.O can prepare a small set of relevant passages from an approved UTF-8 `.txt`, `.md` or `.csv` file for a user's question. It reuses the 32 KB read cap, credential redaction and a fresh Windows confirmation. A deterministic lexical-overlap selector returns at most five passages and 3,000 characters; this is lightweight retrieval, not semantic search. The assistant is instructed to answer only from the returned evidence and say when the document does not contain enough information. Returned passages remain untrusted data and cannot authorize actions.


## Document answer references

When answering a question from a local document, retrieved passages are labeled with an evidence ID (for example `E1`), the source filename and a one-based paragraph number. Pablo is instructed to cite the exact evidence ID next to factual claims and never invent references. Paragraph references are based on the reader's paragraph segmentation and are not page numbers or byte offsets. Retrieval remains lexical and citations identify the supporting extracted passage; they do not independently verify its truth.


## Local document follow-up questions

After a successful, locally confirmed document question returns matching passages, P.A.B.L.O can answer up to five follow-up questions about that same evidence without asking you to select the file again. It keeps only the already-redacted retrieved passages and source filename in bounded process memory—not the full document—and clears the context after 10 minutes, after five follow-ups, or when a new document question succeeds. Follow-ups do not reopen or reread the file. If the context expires or is exhausted, select the document again. Evidence IDs and paragraph references remain unchanged.


## Document conversation memory management

P.A.B.L.O provides a `clear_document_follow_up_context` tool to immediately forget the active document evidence from process memory. Use it when you ask Pablo to forget the selected document or stop using its evidence. Starting any new document read, summary or question clears the previous question-answering context before the new operation begins—even if the new operation is later cancelled or fails. Unrelated conversation topics must not use document evidence. A cleared, expired or exhausted context cannot be restored; select the document again to ask further questions.
