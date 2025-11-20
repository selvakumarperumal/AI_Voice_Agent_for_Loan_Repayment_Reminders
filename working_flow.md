```mermaid
graph TD
    Start([Start Campaign]) --> CheckDB[Query Database<br/>Get Customers Due in 3 Days]
    
    CheckDB --> HasCustomers{Customers<br/>Found?}
    HasCustomers -->|No| EndNone([End: No Reminders Needed])
    HasCustomers -->|Yes| ShowList[Display Customer List<br/>Name, EMI, Due Date]
    
    ShowList --> SetupTrunk[Setup SIP Trunk<br/>Connect to Twilio]
    SetupTrunk --> TrunkCreated{Trunk<br/>Created?}
    TrunkCreated -->|Failed| EndError([End: Setup Failed])
    TrunkCreated -->|Success| LoopStart[Start Customer Loop]
    
    LoopStart --> NextCustomer{More<br/>Customers?}
    NextCustomer -->|No| ShowResults[Display Campaign Results<br/>Status for Each Customer]
    ShowResults --> EndSuccess([End: Campaign Complete])
    
    NextCustomer -->|Yes| InitCall[Initialize Call<br/>Create SIP Participant]
    InitCall --> DialPhone[Dial Customer Phone<br/>via Twilio]
    
    DialPhone --> Answered{Call<br/>Answered?}
    Answered -->|No| LogFailed[Update Status: Failed]
    LogFailed --> Wait1[Wait 5 Seconds]
    Wait1 --> NextCustomer
    
    Answered -->|Yes| SpawnAgent[Spawn AI Agent Worker<br/>in LiveKit Room]
    SpawnAgent --> LoadInfo[Load Customer Info<br/>Loan ID, EMI, Due Date]
    LoadInfo --> InitAI[Initialize AI Services<br/>STT: Deepgram<br/>LLM: Gemini<br/>TTS: AWS Polly<br/>VAD: Silero]
    
    InitAI --> Greeting[Agent Speaks First<br/>'Hello, this is XYZ Bank.<br/>Am I speaking with Name?']
    Greeting --> UpdateLog1[Update Status: Contacted]
    
    UpdateLog1 --> Conversation[Start Conversation Loop]
    Conversation --> Listen[VAD Detects Speech]
    Listen --> STT[Speech-to-Text<br/>Convert Audio to Text]
    STT --> LLM[Send to Gemini LLM<br/>With Customer Context]
    
    LLM --> CheckIntent{Understand<br/>Intent}
    
    CheckIntent -->|Confirm Payment| ConfirmAD{Auto-Debit<br/>Enabled?}
    ConfirmAD -->|Yes| AskBalance[Ask: 'Do you have<br/>sufficient balance?']
    ConfirmAD -->|No| OfferLink[Offer: 'Should I send<br/>payment link via SMS?']
    
    CheckIntent -->|Request Reschedule| OfferReschedule[Offer: 'I can help<br/>reschedule. What date works?']
    
    CheckIntent -->|General Question| Answer[Answer Question<br/>Using LLM]
    
    CheckIntent -->|End Call| CallComplete[Call Complete]
    
    AskBalance --> TTS[Text-to-Speech<br/>Generate Audio Response]
    OfferLink --> TTS
    OfferReschedule --> TTS
    Answer --> TTS
    
    TTS --> PlayAudio[Stream Audio to Customer]
    PlayAudio --> TurnDetection{Customer<br/>Speaking?}
    
    TurnDetection -->|Yes| Listen
    TurnDetection -->|No, Silence| WaitResponse[Wait for Response]
    WaitResponse --> CheckDuration{Call > 2min<br/>or Done?}
    CheckDuration -->|No| TurnDetection
    CheckDuration -->|Yes| PoliteEnd[Agent: 'Thank you.<br/>Have a great day!']
    
    PoliteEnd --> CallComplete
    CallComplete --> LogOutcome[Update Database<br/>Status: Confirmed/Rescheduled/Failed]
    LogOutcome --> Wait2[Wait 5 Seconds]
    Wait2 --> NextCustomer
    
    style Start fill:#4CAF50,color:#fff
    style EndSuccess fill:#4CAF50,color:#fff
    style EndNone fill:#FF9800,color:#fff
    style EndError fill:#f44336,color:#fff
    style Conversation fill:#2196F3,color:#fff
    style LLM fill:#9C27B0,color:#fff
    style TTS fill:#9C27B0,color:#fff
    style STT fill:#9C27B0,color:#fff

```