# Undugu Vero workspace consolidation checkpoint

Observed 29 November 2026 (Africa/Nairobi). This checkpoint records the branch and acceptance evidence available during consolidation. The release and work-item ledgers remain authoritative.

| Repository | Main | Develop | Staging | Open PRs |
| --- | --- | --- | --- | ---: |
| unduguvero/uvse | `fa1270f9e8d5424c549f3f1b6f1c59f44a2a22a0` | `e7e550358e8aedc01a52e90458bb3550cbb3bc7b` | `299b2397860d3e20ee8b367c94b0175335bf8dcf` | 0 |
| unduguvero/uvse-api | `a26ea19f8e13ff9c5639b90f9f6d55f052a0c2e4` | `7defbc8a6cef2c2cb7690840f07fba182e2029db` | `587568fc0f3503012011d4926acfb870dece2a9e` | 0 |
| unduguvero/uvse-design-tokens | `2885bc88550fc8a9bd0558add84dfc83a3e3596e` | `d217aeab7270273b12cfe32361bacc694b2d36c2` | `552ca064f9fddd7636ef7d587eca27432ebc5f83` | 0 |
| unduguvero/uvse-mobile | `e7ccc786bc19b90f2df83544156bde6df78547cc` | `49d2969c4fffa08c43afe2201ee43e33c313f3b9` | `c0d580ba62c23b6a9d76ffcbe10ffcca959e1a20` | 0 |
| unduguvero/uvse-nativekit | `af026aa8aedf9605f1df32846c8d929f89efde4f` | `5fd6356c56df3f9268dc4a736fbcba57dcddabe7` | `1955950c8ea863e40bd78defd26f749f75807dab` | 0 |
| unduguvero/uvse-surfacekit | `930dd9508ce1b8c58b7eeee30629e4fb8b1653d4` | `ba73c96fb72186fd773d84c06fede4cce11d78b7` | `4b27b914af015a0dbbff3b6a5fb529e28f8e8354` | 0 |
| unduguvero/uvse-web | `fbefdc9b5375126b8788f138eb1b4ca784f07575` | `12de59ff37ad6693793d2c1f949bd0f1d727ccd7` | `025867b54fe7f78d02ec05bfb9921a5cd8b78961` | 0 |
| unduguvero/unduguvero-workspace | `ef8b0560b1bdb81b8ea48d46ae8226225e5b24bb` | `bbe5f73bde3fc373e8fe20583fc1c19785ee72c6` | `d9633c7fe941a4679e1ddac099644b414e2ab839` | 0 |

Lifecycle branches preserve the integration, acceptance candidate and production-source roles. Keep pending changes on the approved integration path. Start subsequent feature work from freshly verified `origin/develop`.

Continue using the separate GitHub accounts. Current billing evidence is required before a write that triggers hosted validation. The separate account policy has a USD 9 routine limit and USD 3 emergency reserve for each confirmed USD 12 allowance. Keep existing independent review and release approval gates.

## Workspace and recovery

The consolidation checked each canonical product repository, both workspace-management repositories and the separate infrastructure authority. Repository-linked worktrees with verified recovery were retired when idle and clean. The product documentation repository owns acceptance and implementation evidence.

Five already-integrated branches were retired with exact-ref checks after recovery verification. The active PR branches and historical stashes are preserved. The GitHub branch protection endpoints returned an eligibility error for the private repositories and the observed lifecycle branch list had no protected flag. Apply the documented independent review process on every promotion.

The operator-local evidence index identifies prior Git contents and full verified worktree snapshots. Keep that material access-restricted and test restoration in isolation.

The parent configuration matches the management main/staging baseline. Develop has new targets that depend on develop-only API and Mobile scripts. Coordinate those changes before advancing the parent configuration.

The Finance docs checkout and API worktree carry local-only unfinished changes. Coordinate with the active checkout owner before changing those files.
