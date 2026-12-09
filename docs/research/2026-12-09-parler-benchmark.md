# Indic Parler-TTS on the laptop CPU

Date: 2026-12-09
Subject: `ai4bharat/indic-parler-tts` (Apache-2.0), revision `660bc53c64ae83150613264111708a0465211237`, run by `tools/parler_bench` and checked by `tools/whisper_check.py`.
Outcome: **Ruling: Parler not adopted — Kannada loose WER 39 % above 25 %.** Speed and memory pass. See decision D21 in the [design spec](../superpowers/specs/2026-11-15-parakh-design.md#12-decisions).

## Setup

| Item | Value |
|---|---|
| Hardware | Intel Core Ultra 5 225U, 16 GB RAM (15.48 GB visible to Windows), no GPU, Windows 11 |
| Free memory before the run | 6.91 GB, with Chrome closed (about 3 GB with it open), read from `Win32_OperatingSystem` just before the run |
| Software | torch 2.15.0+cpu, transformers 4.46.1, parler-tts 0.2.2 (pinned commit `d108732c`), sentencepiece 0.2.0, protobuf 4.25.9 |
| Text encoder | `google/flan-t5-large` tokenizer, as the model card sets |
| Command | `uv run --project tools/parler_bench python -m parler_bench --out tools/parler_bench/out`, which takes the heavy-model lock itself |
| Sentences | 7 synthetic clinic lines from `tools/parler_bench/parler_bench/sentences.yaml`: 1 English warm-up, then 2 each in Hindi, Kannada and Tamil, in native script |
| Voices | The model card's speakers: Rohit (Hindi), Suresh (Kannada), Jaya (Tamil), each described as calm, moderate pace, no background noise |

The first attempt failed before any audio was made. descript-audiotools, which parler-tts needs, pins protobuf below 5. sentencepiece 0.2.1 and later ship code that imports `google.protobuf.runtime_version`, which only exists in protobuf 5.26 and later. The tokenizers then failed with `cannot import name 'runtime_version' from 'google.protobuf'`. The tool now constrains sentencepiece below 0.2.1 (`cb13d53`).

## Speed and memory

Model load took 14.5 s. RTF is synthesis time over audio duration.

| Clip | Language | Audio (s) | Synthesis (s) | RTF | RSS after (MB) |
|---|---|---|---|---|---|
| s01-en (warm-up, not counted) | en | 4.70 | 32.03 | 6.81 | 4161 |
| s02-hi | hi | 4.32 | 22.33 | 5.17 | 4194 |
| s03-hi | hi | 5.29 | 26.87 | 5.08 | 4228 |
| s04-kn | kn | 4.05 | 20.16 | 4.97 | 4228 |
| s05-kn | kn | 2.53 | 12.58 | 4.97 | 4228 |
| s06-ta | ta | 3.47 | 17.39 | 5.01 | 4228 |
| s07-ta | ta | 1.87 | 9.48 | 5.07 | 4228 |

- Mean RTF after the warm-up: **5.05** (maximum 5.17). The RTF is flat across languages and sentence lengths.
- Peak RSS: **4228 MB**. Memory stopped growing after the third synthesis (s03-hi).

## Intelligibility

`tools/whisper_check.py` sent the 7 clips to Groq `whisper-large-v3-turbo` with the language hint and scored loose WER against the input text (`hi-en`, `kn-en`, `ta-en` normaliser rules; `en` for the warm-up).

| Clip | Loose WER | Whisper transcript |
|---|---|---|
| s01-en | 8 % | Hello, I would like to book an appointment with Dr. Rao for tomorrow. |
| s02-hi | 0 % | नमस्ते मुझे कल डॉक्टर राव के साथ अपॉइंटमेंट चाहिए। |
| s03-hi | 25 % | मेरा नमबर 979-2001-846 है |
| s04-kn | 57 % | ನಮಸ್ಕಾರಾ, ನಾಲೆ ಡಾಕ್ಟರ ರಾವಜತೆ ಅಪಾಯಂಟ್ಮೆಂಟ್ಮೆಂಟ್ಮೆಂಟ್ಮೆಂಟ್ಮೆಂಟ್ಮೆಂ. |
| s05-kn | 20 % | ನಾಳೆ ಬೆಳಿಗೆ ಹತ್ತು ಗಂಟೆಗೆ ಬರವಹುದಾ. |
| s06-ta | 43 % | வணக்கம் நாளக்கு டாக்டர் ராவ்கிட்ட அப்போய்ண்மென்ட் வேணும். |
| s07-ta | 0 % | நாளை மாலை நான்கு மனிக்கு வரலாமா? |

Mean per language: Hindi **12.5 %**, Kannada **39 %** (38.6), Tamil **21 %** (21.4), English 8 %. `whisper_check.py` prints Hindi as 12 %, because Python rounds half to even.

- s03-hi: Whisper wrote the spoken digits as numerals grouped like a phone number (`979-2001-846`, where the text says 9739 201 846): it dropped a 3 and added a 0.
- s04-kn: the turbo model fell into a repetition loop on "ಮೆಂಟ್" and lost the final word "ಬೇಕು". It also joined "ರಾವ್ ಜೊತೆ" into one word.
- s06-ta: "ராவ் கிட்ட" came back as one word, and "அப்பாயின்ட்மெண்ட்" lost a vowel.

### Diagnostic cross-check (does not change the ruling)

Because s04-kn alone carries the Kannada failure, it was sent once more to Groq `whisper-large-v3` (not turbo), which D21 does not name. The loop disappeared and "ಬೇಕು" came back: `ನಮಸ್ಕಾರ ನಾಳೆ ಡೋಕ್ಟರ್ ರಾವುಜತೆ ಅಪಾಯ್ಟ್ಮೆಂಟ್ ಬೇಕು.` The clip still scored 43 %. Both models joined "ರಾವ್ ಜೊತೆ" into one word, and both lost the "ಇಂ" of "ಅಪಾಯಿಂಟ್‌ಮೆಂಟ್". With this transcript the Kannada mean would be about 31 %, still above 25 %. So the failure is not only a decode loop: the Kannada audio itself runs words together.

## Listening notes

Claude cannot listen to audio, so these notes are measurements of three clips, not judgements by ear. Yatin's listening notes are still to be added.

| Clip | First 50 ms | Last 50 ms | Quietest 50 ms | Peak |
|---|---|---|---|---|
| s02-hi | -80 dBFS | -66 dBFS | -81 dBFS | -3.0 dBFS |
| s04-kn | -27 dBFS | -37 dBFS | -79 dBFS | -4.8 dBFS |
| s06-ta | -30 dBFS | -31 dBFS | -65 dBFS | -3.1 dBFS |

- No clip clips (no sample at full scale). All are 44.1 kHz mono 16-bit.
- Both Hindi clips start and end in silence (-79 dBFS or quieter at the start, -65 or quieter at the end). The English warm-up starts at -40 dBFS and ends at -54.
- All four Kannada and Tamil clips start and end with signal: s04-kn and s06-ta as in the table, s05-kn at -26 and -27 dBFS, and s07-ta at -32 and -31 dBFS. Speech may be cut at both edges. Whisper still heard the first and last words of s04-kn and s06-ta, so any cut is short.

## Verdict against D21

| Threshold | Limit | Measured | Result |
|---|---|---|---|
| Mean RTF after warm-up | 10 or less | 5.05 | Pass |
| Peak RSS | 6000 MB or less | 4228 MB | Pass |
| Loose WER, Hindi | 25 % or less | 12.5 % | Pass |
| Loose WER, Kannada | 25 % or less | 39 % | **Fail** |
| Loose WER, Tamil | 25 % or less | 21 % | Pass |

**Ruling: Parler not adopted — Kannada loose WER 39 % above 25 %.** Task 9 (the Parler engine) is skipped. Parler goes on the backlog as an offline engine on faster hardware, and edge-tts stays the only synthetic engine. D9 is unchanged: Parakh publishes scenario text and the build script, and no audio, because no Parler clips exist for the packs.

Limits of this result:
- Two sentences per language is a small sample; one clip decides the Kannada mean.
- Groq Whisper is itself weak on Kannada and Tamil, so part of every WER here is the transcriber's error, not Parler's. D21 accepted that when it named Groq Whisper as the judge of intelligibility.

## What adoption would have cost

- **Build time:** the three packs have 101 caller turns (Hinglish 53, Kannada 24, Tamil 24). At the measured 3.6 s of audio per sentence and an RTF of 5.05, that is about 18 s per turn, or about 31 minutes for all three packs, plus about 47 s to load and warm up.
- **Disk:** 3.6 GB for the model in the Hugging Face cache, plus 1.1 GB for the tool's own environment with CPU torch.
- **Memory:** 4.2 GB at peak. That fits only with Chrome closed, since about 3 GB is free with it open. Every pack rebuild would need Chrome closed for about half an hour.
