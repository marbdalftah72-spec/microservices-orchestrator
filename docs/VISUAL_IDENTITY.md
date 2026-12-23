# Visual Identity — Microservices Orchestrator

![Microservices Orchestrator logo](../assets/logo.svg)

![Python](https://img.shields.io/badge/Python-stdlib%20only-3776AB?logo=python&logoColor=white)
![GitHub](https://img.shields.io/badge/GitHub-repository-181717?logo=github&logoColor=white)
![LinkedIn](https://img.shields.io/badge/LinkedIn-Ammar%20Abdelfattah-0A66C2?logo=linkedin&logoColor=white)
![Tests](https://img.shields.io/badge/tests-63%20passing-2ea44f?logo=pytest&logoColor=white)

## Logo

The mark is an original control-plane motif: one white hub (the
orchestrator facade) connected to six coloured nodes (services /
placement nodes). It is drawn from plain geometry, with no third-party
artwork, so it can be reused anywhere in this repository.

| Asset | Size | Use |
|---|---|---|
| `assets/logo.svg` | scalable | README header, docs, badges |
| `assets/logo.png` | 512 x 512 | avatars, cards, thumbnails |
| `assets/social-preview.png` | 1280 x 640 | repository Social preview setting |

## Palette

| Role | Colour |
|---|---|
| Background | `#0f2027` |
| Hub accent | `#38bdf8` |
| Node colours | `#38bdf8`, `#34d399`, `#fbbf24`, `#f472b6`, `#a78bfa`, `#fb923c` |
| Text on dark | `#ffffff` / `#e2e8f0` |

## Scope note

Instances in this project are modelled, not real containers: it is the
control-plane logic (registry, scheduling, deployment, scaling,
observability) in pure Python standard library, runnable anywhere
Python runs. The visuals say exactly that and nothing larger.
