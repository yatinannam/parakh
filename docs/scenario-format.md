# Scenario format

A scenario is a YAML file validated by pydantic. This is the booking scenario, [`scenarios/hinglish/clinic-book-hinglish-01.yaml`](../scenarios/hinglish/clinic-book-hinglish-01.yaml):

```yaml
schema_version: 1
id: clinic-book-hinglish-01
title: Book a follow-up with Dr. Rao (Hinglish)
language: hi-en
domain: clinic
clock: "2026-11-19T10:00:00+05:30"
agent_speaks_first: true
goal: "A successful call books a follow-up with Dr. Rao for kal (2026-11-20) at 10:30 and confirms the phone number 9845012345."
caller:
  voice: hi-IN-SwaraNeural
  rate: "+0%"
hms_seed: seeds/clinic_basic.yaml
expect:
  hms:
    appointments:
      - { doctor_id: dr-rao, date: "2026-11-20", time: "10:30", patient_phone: "9845012345" }
    exact_count: true
turns:
  - say: "Hello, mujhe Dr. Rao ke saath follow-up appointment chahiye."
    ref: "hello mujhe doctor rao ke saath follow up appointment chahiye"
  - say: "Kal subah, agar possible ho toh saadhe das baje."
  - say: "Haan, mera number hai nine eight four five, zero one two, three four five."
    ref: "haan mera number hai 9845012345"
  - say: "Haan, sahi hai. Thank you, bye."
limits: { max_turns: 12, response_timeout_s: 15, call_timeout_s: 180 }
```

| Field | Meaning |
|---|---|
| `schema_version` | Always `1`. |
| `id` | Unique name of the scenario; it appears in reports and names recordings. |
| `title` | One line for people. |
| `language` | `hi-en`, `kn-en`, `ta-en`, `hi` or `en`. It picks the scoring rules. |
| `domain` | Free text; `clinic` in every scenario of this pack. |
| `turns` | What the caller says, in order. Each turn has a `say`, and may have a `ref` and a `barge_in`. |
| `say` | Text the caller's TTS speaks, in the script the voice reads best. |
| `ref` | Reference transcript for WER. Defaults to `say`. |
| `clock` | Frozen "now" for the scenario, with a timezone offset. The clinic agent reads the same value from its own `config.yaml`, and with `run --hms` Parakh also sends it to the HMS on reset, so the HMS refuses past slots. |
| `goal` | One sentence on what a successful call achieves. It goes to the judge and into the report. Optional. |
| `hms_seed` | Path, relative to the working directory, of the seed file (doctors and their hours) that `run --hms` sends to the HMS on every reset. |
| `expect` | The end state task success compares with: `expect.hms.appointments` (doctor, date, time and phone, normalised) and `exact_count` (when true, an extra booking fails the task). Needs `hms_seed`. |
| `agent_speaks_first` | Wait for the agent's greeting (default `true`), or speak after 1 s of silence. |
| `caller` | edge-tts voice, rate and pitch. |
| `limits` | `max_turns` (at least 1), `response_timeout_s` (default 8; the Hinglish scenarios use 15, because a reply with two tool calls can take about 9 s) and `call_timeout_s` (finite, above 0). |
| `barge_in` | On a turn: `{ after_agent_ms: N }` (N of 0 or more) starts the turn N ms into the agent's reply. |

[`scenarios/hinglish/clinic-bargein-hinglish-01.yaml`](../scenarios/hinglish/clinic-bargein-hinglish-01.yaml) uses `barge_in: { after_agent_ms: 1200 }` on its second turn. All scenario content is synthetic: invented names, numbers and clinics.
