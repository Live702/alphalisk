## Flows and Behaviors

### Caller Outcome Flow

```
Caller FLOW
Need helper work?
├─ YES → run Helper FLOW
│  ├─ HELPER-DONE → STOP
│  └─ HELPER-BLOCKED → STOP
└─ NO → STOP

Helper FLOW
Can the helper complete the work?
├─ YES → follow caller HELPER-DONE
└─ NO  → follow caller HELPER-BLOCKED
```
