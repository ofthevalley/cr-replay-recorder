# Sample Recording Benchmarks

Drift measurements for 11 bundled sample plans recorded at 1080x1920, 60 fps (`drift.py`, comparing the recorded client frames against `truth/<slug>.json.gz` every 0.25 s):

| Game | Bottom | Top | Score (video = ref) | Length | Units on the same spot | Max tower health gap | Unique frames/s |
|---|---|---|---|---|---|---|---|
| `v2-hog_v3-giant` | GolemSmash v2, Hog Rider | GolemSmash v3, Giant | 0-3 | 2:06 | 99.66% | 2.8% | 57.3 |
| `crrl-lava_v1-bait` | cr-rl PPO, Lava Hound | GolemSmash, Log Bait | 1-3 | 4:24 | 99.59% | 0.0% | 57.0 |
| `crrl-bridgespam_v2-elixirgolem` | cr-rl PPO, Bridge Spam | GolemSmash v2, Elixir Golem | 2-3 | 2:37 | 100.00% | 1.7% | 57.8 |
| `v3-royalgiant_v1-3m` | GolemSmash v3, Royal Giant | GolemSmash, Three Musketeers | 1-2 | 3:55 | 100.00% | 0.0% | 56.6 |
| `v2-miner_sfnet-balloon` | GolemSmash v2, Miner | SF-Net, Balloon | 0-1 | 4:39 | 100.00% | 0.0% | 55.8 |
| `sfnet-goblingiant_crrl-hog` | SF-Net, Goblin Giant | cr-rl PPO, Hog Rider | 2-0 | 3:07 | 99.13% | 0.0% | 57.6 |
| `crrl-drill_v3-golem` | cr-rl PPO, Goblin Drill | GolemSmash v3, Golem | 1-3 | 2:25 | 99.90% | 3.4% | 56.6 |
| `v2-royalgiant_sfnet-3m` | GolemSmash v2, Royal Giant | SF-Net, Three Musketeers | 2-1 | 4:00 | 99.65% | 0.0% | 55.1 |
| `v1-xbow_v3-hog` | GolemSmash, X-Bow | GolemSmash v3, Hog Rider | 0-1 | 5:12 | 99.46% | 0.0% | 56.5 |
| `v3-balloon_v1-bait` | GolemSmash v3, Balloon | GolemSmash, Log Bait | 1-0 | 5:14 | 100.00% | 0.0% | 56.2 |
| `v3-hog_v2-bridgespam` | GolemSmash v3, Hog Rider | GolemSmash v2, Bridge Spam | 1-2 | 5:13 | 100.00% | 0.0% | 57.1 |

Every tower fell at the same 0.25 s step as in the reference trajectory. The client itself draws ~58.6 frames/s in MuMu (cap 60).

## Known deck limitations (v16.635 client build)

Decks the current recorder client build cannot play fully: Royal Hogs, Minion Giant, Mega Knight (evo Archer Queen), Graveyard, Mortar (hero Ice Wizard), Electro Giant (evo).
