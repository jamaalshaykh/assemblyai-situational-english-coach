# Situational English Coach

A real-time multilingual voice tutor powered by AssemblyAI, designed to teach situational English to Urdu-speaking learners.

## Customer Problem

Language learners frequently mix their native language with English loanwords such as restaurant, glass, appointment and reservation.

Traditional language boundaries do not reflect how multilingual speakers naturally communicate.

This reference implementation demonstrates how speech recognition quality directly affects the accuracy and usefulness of downstream language coaching.

## Architecture

```text
Microphone
  -> AssemblyAI STT 3.7 Realtime Agent
  -> Groq GPT-OSS 120B
  -> AssemblyAI English TTS
  -> Audio playback
```

LiveKit provides realtime audio orchestration, conversation management and interruption handling.

The browser interface independently displays the STT transcript, LLM response and TTS output.

## Key Engineering Decisions

1. Modular architecture allows independent evaluation and replacement of each component.

2. LiveKit accelerates reference implementation development but is not a mandatory dependency for the customer's existing architecture.

3. Urdu and English language steering supports naturally mixed-language conversations.

4. Original AssemblyAI transcripts are preserved without LLM-based rewriting or transliteration.

5. English loanwords rendered in Urdu script are not automatically recognition errors. Meaning preservation and script correctness are evaluated separately.

6. The LLM provides situational coaching, contextual corrections and conversational learning instead of literal translation.

7. English-only TTS was selected because English is the target learning language.

8. The managed Voice Agent API was considered, but its Urdu-specific STT configuration could not be verified. The modular approach provides more control over speech recognition.

## Features

Implemented features:

- Streaming transcription
- Urdu and English language steering with automatic language detection
- Conversational tutoring
- Automatic turn detection
- Interruption handling
- Independent STT, LLM and TTS pipeline visibility
- Raw AssemblyAI STT text export
- Runtime telemetry
- Temporary browser LiveKit tokens issued by the backend

Not implemented:

- Full conversation report export containing LLM and TTS events

## Installation and Running

The verified environment is **Python 3.11.9** with a Windows virtual environment named `.venv311`.

### Create the environment

From the project root in PowerShell:

```powershell
py -3.11 -m venv .venv311
.\.venv311\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The pinned environment includes AssemblyAI 1.10.14, Groq 1.7.0, LiveKit 1.2.1, LiveKit Agents 1.9.1, LiveKit API 2.0.1, LiveKit AssemblyAI/OpenAI/Silero plugins 1.9.1, OpenAI 3.65.0, PyAudio 0.2.14 and python-dotenv 1.2.4.

### Configure credentials

Copy `.env.example` to `.env` and replace every placeholder with the real credential. Keep `.env` private and never commit it.

### Start the LiveKit worker

Run this in a dedicated PowerShell terminal:

```powershell
cd "C:\Users\Admin\Desktop\ASSEMBLY.AI\Take home"
.\.venv311\Scripts\Activate.ps1

$proxyNames=@('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy')
foreach ($name in $proxyNames) {
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}

python livekit_tutor.py dev --url $env:LIVEKIT_URL
```

The proxy cleanup is required in the verified local environment because a dead localhost proxy otherwise prevents LiveKit Cloud connections.

### Start the browser server

Run this in a second PowerShell terminal:

```powershell
cd "C:\Users\Admin\Desktop\ASSEMBLY.AI\Take home"
.\.venv311\Scripts\Activate.ps1

$proxyNames=@('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','http_proxy','https_proxy','all_proxy')
foreach ($name in $proxyNames) {
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}

python web_server.py
```

Open the browser interface at [http://localhost:8000/](http://localhost:8000/), then select **Start conversation**.

The original standalone fallback modules remain available:

- `main.py` — standalone microphone, AssemblyAI STT, LLM and TTS flow
- `stt.py` — standalone AssemblyAI STT test
- `llm.py` — Groq tutor integration
- `tts.py` — AssemblyAI English TTS integration
- `livekit_tutor.py` — LiveKit worker
- `web_server.py` — browser server and temporary-token endpoint

## Customer Technical Evaluation

The incumbent provider and customer's production architecture have not been disclosed.

Before recommending migration, establish:

- Current architecture and provider
- Supported language pairs
- Regional accents and audio environments
- Current pain points
- Traffic volume
- Acceptance criteria and commercial constraints

Run identical audio through AssemblyAI and the incumbent, keeping downstream LLM and TTS unchanged when isolating STT performance.

Use human-verified reference transcripts and consistent normalization rules.

Evaluation metrics:

- Normalized word error rate
- Loanword and target-term recall
- Critical information accuracy
- Script accuracy
- Time to complete transcript
- Premature cutoff rate
- Voice-to-voice response latency
- Lesson success rate
- Interruption success rate
- Cost per successful learning interaction

Report P50 and P95 latency when enough samples are available.

## Test Scenarios

- TC01: Urdu with English loanwords — not formally measured
- TC02: Quantity and negation preservation — not formally measured
- TC03: Natural hesitation and turn detection — not formally measured
- TC04: Situational coaching and contextual follow-up — not formally measured
- TC05: Interruption and contextual correction — not formally measured
- TC06: Incorrect English repetition and tutor feedback — not formally measured

No benchmark results are claimed. Incumbent comparison is pending customer access.

## Observed Findings

Automatic language identification initially classified spoken Urdu as Hindi in multiple tests.

Urdu steering improved native Urdu-script output in observed samples, although occasional script inconsistencies remained.

English loanwords including restaurant, glass and appointment were recognisable when rendered in Urdu script.

These observations motivated separate evaluation of semantic accuracy, language identification and script correctness.

## Migration Strategy

1. Discover the existing architecture.
2. Establish the incumbent baseline.
3. Integrate an AssemblyAI provider adapter.
4. Run offline comparative evaluation.
5. Run shadow evaluation on consented traffic.
6. Begin controlled rollout.
7. Monitor agreed acceptance criteria.
8. Maintain rollback capability.

Recommend migration only when evidence demonstrates improved learner outcomes at acceptable latency, cost and integration effort.

## Known Limitations

- Limited evaluation sample size.
- Occasional language and script inconsistencies.
- No completed incumbent comparison.
- Transcription-based feedback is not pronunciation assessment.
- Formal benchmark results are not measured.
- Full conversation report export is not implemented; only raw AssemblyAI STT export is available.
- The browser worker and server require separate running processes.
- The verified environment requires removal of the configured dead localhost proxy before LiveKit Cloud access.

## Security

Permanent credentials remain on the backend. The frontend receives temporary LiveKit tokens.

The repository ignore rules exclude:

```text
.env
.env.*
!.env.example
.venv/
.venv311/
venv/
__pycache__/
*.pyc
*.wav
*.mp3
*.log
node_modules/
```

Never commit API keys, secrets, access tokens or private recordings.

Verify the repository before publication.
