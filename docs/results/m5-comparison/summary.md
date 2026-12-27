# Parakh summary

### hi-en

| Preset | Setup | Completed | Loose WER | Latency p50 / p95 | Stop p50 | Task pass | Judge mean |
|---|---|---|---|---|---|---|---|
| clean | local:faster-whisper-small / openai/gpt-oss-20b | 4/4 | 32.1 % | 4541 / 7744 ms (n=16) | 338 ms | 0/4 | 2.3 |
| clean | whisper-large-v3-turbo / openai/gpt-oss-20b | 4/4 | 2.5 % | 3799 / 6219 ms (n=16) | 110 ms | 0/4 | 3.4 |
| phone | local:faster-whisper-small / openai/gpt-oss-20b | 4/4 | 37.9 % | 5398 / 9061 ms (n=16) | 393 ms | 0/4 | 2.9 |
| phone | whisper-large-v3-turbo / openai/gpt-oss-20b | 3/4 | 6.9 % | 3094 / 5894 ms (n=12) | 398 ms | 0/4 | 2.7 |
| phone_noisy | local:faster-whisper-small / openai/gpt-oss-20b | 1/4 | 66.7 % | 7267 / 8837 ms (n=6) | n/a | 0/4 | 2.2 |
| phone_noisy | whisper-large-v3-turbo / openai/gpt-oss-20b | 2/4 | 90.5 % | 3480 / 8147 ms (n=8) | n/a | 1/4 | 3.8 |
| phone_lossy | local:faster-whisper-small / openai/gpt-oss-20b | 4/4 | 42.4 % | 5849 / 8205 ms (n=16) | 389 ms | 0/4 | 2.7 |
| phone_lossy | whisper-large-v3-turbo / openai/gpt-oss-20b | 3/4 | 17.0 % | 2929 / 5313 ms (n=12) | 391 ms | 0/4 | 3.2 |
| bad_line | local:faster-whisper-small / openai/gpt-oss-20b | 3/4 | 99.5 % | 5235 / 7548 ms (n=14) | 260 ms | 0/4 | 2.4 |
| bad_line | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/4 | 97.1 % | 8706 / 9455 ms (n=7) | 286 ms | 0/4 | 2.2 |

### kn-en

| Preset | Setup | Completed | Loose WER | Latency p50 / p95 | Stop p50 | Task pass | Judge mean |
|---|---|---|---|---|---|---|---|
| clean | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 140.0 % | 5573 / 7281 ms (n=4) | n/a | 0/1 | 1.8 |
| clean | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 90.0 % | 3650 / 6160 ms (n=4) | n/a | 0/1 | 2.0 |
| phone | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 100.0 % | 7975 / 9321 ms (n=4) | n/a | 0/1 | 2.2 |
| phone | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 50.0 % | 3956 / 6280 ms (n=4) | n/a | 0/1 | 1.8 |
| phone_noisy | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | n/a | n/a | 0/1 | n/a |
| phone_noisy | whisper-large-v3-turbo / openai/gpt-oss-20b | 0/1 | n/a | n/a | n/a | 0/1 | n/a |
| phone_lossy | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 85.0 % | 6542 / 8498 ms (n=4) | n/a | 0/1 | 1.8 |
| phone_lossy | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 60.0 % | 3148 / 5152 ms (n=4) | n/a | 0/1 | 1.5 |
| bad_line | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | 8060 / 9188 ms (n=2) | n/a | 0/1 | 2.2 |
| bad_line | whisper-large-v3-turbo / openai/gpt-oss-20b | 0/1 | n/a | 5239 / 8395 ms (n=2) | n/a | 0/1 | 1.8 |

### ta-en

| Preset | Setup | Completed | Loose WER | Latency p50 / p95 | Stop p50 | Task pass | Judge mean |
|---|---|---|---|---|---|---|---|
| clean | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 72.2 % | 6206 / 7379 ms (n=4) | n/a | 0/1 | 3.0 |
| clean | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 35.7 % (1 turn left out) | 4264 / 5822 ms (n=4) | n/a | 0/1 | 2.0 |
| phone | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | 6056 / 6056 ms (n=1) | n/a | 0/1 | 2.5 |
| phone | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 14.3 % (2 turns left out) | 3830 / 5502 ms (n=4) | n/a | 0/1 | 4.0 |
| phone_noisy | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | n/a | n/a | 0/1 | n/a |
| phone_noisy | whisper-large-v3-turbo / openai/gpt-oss-20b | 0/1 | n/a | n/a | n/a | 0/1 | n/a |
| phone_lossy | local:faster-whisper-small / openai/gpt-oss-20b | 1/1 | 77.8 % | 3913 / 7439 ms (n=4) | n/a | 0/1 | 2.0 |
| phone_lossy | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 14.3 % (2 turns left out) | 6482 / 10545 ms (n=4) | n/a | 0/1 | 2.0 |
| bad_line | local:faster-whisper-small / openai/gpt-oss-20b | 0/1 | n/a | 4648 / 6920 ms (n=2) | n/a | 0/1 | 2.2 |
| bad_line | whisper-large-v3-turbo / openai/gpt-oss-20b | 1/1 | 66.7 % | 4610 / 8120 ms (n=4) | n/a | 0/1 | 3.8 |

Loose WER is the mean over completed runs, without the turns transcribed in a script Parakh cannot compare (shown as left out). Latency pools every answered turn, n in all, including turns of runs that did not complete. Stop p50 is the median over barge-in turns where the agent yielded. Task pass counts every run in the cell with an expected booking. Judge mean covers the runs the judge rated. Each cell uses the newest report per scenario, preset and setup.

Left out: 5 runs that did not measure the agent (rate_limited 5).
