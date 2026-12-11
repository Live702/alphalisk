## Flows and Behaviors

### Prose Handoff Flow

```
Classify the candidate.
└─ Hand off to CLASSIFY CANDIDATES

CLASSIFY CANDIDATES
└─ For each candidate doc:
   ├─ spec → copy in
   │  └─ then hand off to MORE CANDIDATES
   └─ session brain → exclude
      └─ then hand off to MORE CANDIDATES

MORE CANDIDATES
└─ More candidates remain?
   ├─ YES → hand off to CLASSIFY CANDIDATES
   └─ NO → all candidates classified
```
