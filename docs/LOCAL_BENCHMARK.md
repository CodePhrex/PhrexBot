# Local inference benchmark baseline

Release: 198e2afcf10aae5eef99a2efe0aacea72e656814
Date: 2026-11-30. Sequential local API trials, fixed prompt `Reply with the word READY.`, context 2048, generation limit 16, keep_alive 2m, request timeout 120s.

| Model | Trial | Wall ms | Load ms | Prompt ms | Generation ms | Tokens | Exact READY |
|---|---:|---:|---:|---:|---:|---:|---|
| llama3.2:latest | 1 | 12940 | 8297.7112 | 3173.055 | 256.763 | 2 | yes |
| llama3.2:latest | 2 | 838 | 54.0999 | 359.416 | 370.403 | 2 | yes |
| mimo-v2.6:latest | 1 | 53597 | 33372.2835 | 4847.015 | 14707.812 | 16 | yes |
| mimo-v2.6:latest | 2 | 20221 | 6409.737 | 1701.876 | 11444.059 | 14 | yes |

Second-trial latency ratio: 24.13x. This supports evaluating a lightweight tier for closed-vocabulary public requests. No production configuration change. Trials were not randomized; residency, concurrent load and true cold starts were not controlled. Exact READY does not establish reasoning quality. Preserve authorization, private evidence routing and shared admission. Cloud remains disabled. Next: bounded lightweight context and explicit opt-in routing with regression coverage.

## Concise Lite candidate
Warm observations supplied by operator: 14.320s and 14.860s, 4.1 tokens/s. Generation dominates. Candidate requests 25 words or fewer when sufficient, retaining the existing hard token budget and essential qualifications. Acceptance requires five sequential matched public questions per profile, recording latency, generated tokens, throughput, completion and factual quality. Do not claim improvement before live measurement. Thread allocation remains engine default pending controlled tests.
