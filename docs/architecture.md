# AquaWatch architecture

Diagrams are Mermaid: they render on GitHub and in VS Code (Markdown preview with a Mermaid extension), or paste
them into https://mermaid.live to export PNG/SVG for the report.

## 1. High-level architecture

```mermaid
flowchart LR
    user([Fish owner]) -->|upload video / pick sample| ui[Streamlit UI<br/>p1/app.py]
    client([Other apps]) -->|HTTP JSON| api[REST API<br/>api/server.py]
    ui --> runner[runner<br/>p1/runner.py]
    api --> runner
    runner --> pipe[Pipeline<br/>core/orchestrator.py]
    pipe --> reg[Registry<br/>mock or real per stage]
    reg --> p2[P2 Perception<br/>detect + track]
    reg --> p3b[P3 Behavior<br/>rules on tracks]
    reg --> p4[P4 Disease<br/>visual classifier]
    reg --> p3f[P3 Fusion<br/>ranked alerts]
    runner --> rec[Recommender<br/>recommender/engine.py]
    rec --> cat[(catalog.json)]
    p4 --> w[(model.joblib)]
    ui -->|right / wrong| fb[(data/feedback<br/>feedback.jsonl)]
    api -->|POST /feedback| fb
    fb --> tune[P3 feedback re-tune<br/>p3/feedback.py]
    tune -.suggested thresholds.-> p3b
```

## 2. Data flow diagram

```mermaid
flowchart TD
    V[/Video file or seed clip/] --> C[Clip<br/>frames, fps, meta.view]
    C --> P2[P2 Perception]
    P2 --> TS[TrackSet<br/>fish boxes per frame, track ids]
    TS --> P3B[P3 Behavior]
    C --> P3B
    TS --> P4[P4 Disease]
    C --> P4
    P3B --> FB[Findings kind=behavior<br/>label, confidence, window, evidence]
    P4 --> FV[Findings kind=visual<br/>+ snapshot crops]
    FB --> P3F[P3 Fusion]
    FV --> P3F
    P3F --> R[Report<br/>ranked Alerts: severity, confidence, message]
    R --> REC[Recommender]
    REC --> PL[Plan<br/>first steps + ranked products + links]
    R --> OUT[/report.json, annotated.mp4, snapshots/]
    PL --> OUT2[/recommendations.json, UI cards/]
    R --> FBK[User feedback right/wrong + rule features]
    FBK --> TUNE[Threshold re-tuning]
```

## 3. Component design

```mermaid
classDiagram
    class Perception { +run(clip) TrackSet }
    class BehaviorAnalyzer { +run(clip, tracks) Finding[] }
    class DiseaseClassifier { +run(clip, tracks) Finding[] }
    class AlertFusion { +run(clip, tracks, findings) Report }
    class Registry { +get(stage) stage instance }
    class Pipeline { +analyze(clip) Report }
    class Recommender { +recommend(report) Plan }
    Pipeline --> Registry : builds stages
    Registry ..> Perception : mock or p2.perception
    Registry ..> BehaviorAnalyzer : mock or p3.behavior
    Registry ..> DiseaseClassifier : mock or p4.disease
    Registry ..> AlertFusion : mock or p3.fusion
    BehaviorAnalyzer --> features : p3/features.py
    BehaviorAnalyzer --> rules : p3/rules.py
    rules --> thresholds : p3/thresholds.py
    DiseaseClassifier --> ModelClassifier : model.joblib
    DiseaseClassifier --> BaselineClassifier : seed clips
```

Interfaces live in `core/interfaces.py`, data types in `core/schemas.py`. Every stage has a mock in `core/mocks.py`,
so members could build and test in parallel.

## 4. Sequence: analyze a video

```mermaid
sequenceDiagram
    actor U as User
    participant UI as UI / REST API
    participant R as runner
    participant P as Pipeline
    participant S2 as P2 Perception
    participant S3 as P3 Behavior
    participant S4 as P4 Disease
    participant F as P3 Fusion
    participant RC as Recommender
    U->>UI: upload video
    UI->>R: resolve_clip(path)
    R->>P: analyze(clip)
    P->>S2: run(clip)
    S2-->>P: TrackSet
    P->>S3: run(clip, tracks)
    S3-->>P: behavior findings
    P->>S4: run(clip, tracks)
    S4-->>P: visual findings
    P->>F: run(clip, tracks, findings)
    F-->>P: Report (ranked alerts)
    P-->>R: Report
    R->>RC: recommend(report)
    RC-->>R: Plan
    R-->>UI: report + plan + annotated video
    UI-->>U: verdict, findings, first steps, products
    U->>UI: 👍 / 👎 on an alert
    UI->>UI: append to feedback.jsonl
```

## 5. Workflow: feedback loop (active learning)

```mermaid
flowchart LR
    A[Alerts shown] --> B{User: is this right?}
    B -->|👍 / 👎| C[(feedback.jsonl<br/>label + rule features)]
    C --> D[python -m p3.feedback]
    D --> E[Search thresholds:<br/>seed F1 + agreement with users]
    E --> F[data/p3/suggested_thresholds.json]
    F -->|P3 reviews, copies into thresholds.py| G[Next release]
    G --> A
```
