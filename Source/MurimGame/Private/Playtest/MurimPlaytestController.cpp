#include "Playtest/MurimPlaytestController.h"

#if !UE_BUILD_SHIPPING

#include "Camera/MurimCameraPawn.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GauntletModule.h"
#include "HAL/CriticalSection.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "HAL/PlatformTime.h"
#include "ImageUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/OutputDevice.h"
#include "Misc/OutputDeviceRedirector.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/ScopeLock.h"
#include "MurimGameModule.h"
#include "Player/MurimPlayerController.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Shell/MurimShellSubsystem.h"
#include "Sky/MurimSkyDirector.h"
#include "UnrealClient.h"
#include "World/MurimWorldSubsystem.h"

IMPLEMENT_INTRINSIC_CLASS(UMurimPlaytestController, MURIMGAME_API, UGauntletTestController, GAUNTLET_API, MurimGame,
                          {})

class FMurimPlaytestLogMonitor final : public FOutputDevice
{
public:
    virtual void Serialize(const TCHAR* V, ELogVerbosity::Type Verbosity, const FName& Category) override
    {
        FScopeLock Lock(&Mutex);
        const FString Line = V ? FString(V) : FString();
        if (Verbosity == ELogVerbosity::Error || Verbosity == ELogVerbosity::Fatal)
        {
            ++ErrorCount;
            CapturedErrors.Add(FString::Printf(TEXT("[%s] %s"), *Category.ToString(), *Line));
        }
        if (Line.Contains(TEXT("Ensure condition failed"), ESearchCase::IgnoreCase))
        {
            ++EnsureCount;
            CapturedErrors.Add(FString::Printf(TEXT("[Ensure:%s] %s"), *Category.ToString(), *Line));
        }
        if (Category == TEXT("LogMurim"))
        {
            CapturedMurimLogs.Add(Line);
        }
    }

    int32 GetErrorCount() const
    {
        FScopeLock Lock(&Mutex);
        return ErrorCount;
    }

    int32 GetEnsureCount() const
    {
        FScopeLock Lock(&Mutex);
        return EnsureCount;
    }

    const TArray<FString>& GetCapturedErrors() const
    {
        return CapturedErrors;
    }

    const TArray<FString>& GetCapturedMurimLogs() const
    {
        return CapturedMurimLogs;
    }

private:
    mutable FCriticalSection Mutex;
    int32 ErrorCount = 0;
    int32 EnsureCount = 0;
    TArray<FString> CapturedErrors;
    TArray<FString> CapturedMurimLogs;
};

namespace
{
constexpr int32 CaptureWidthPx = 1920;
constexpr int32 CaptureHeightPx = 1080;
constexpr double CaptureTimeoutSeconds = 10.0;
constexpr double BootRevealTimeoutSeconds = 60.0;

const TCHAR* KindToString(EMurimPlaytestKind Kind)
{
    switch (Kind)
    {
        case EMurimPlaytestKind::Assert:
            return TEXT("Assert");
        case EMurimPlaytestKind::Capture:
            return TEXT("Capture");
        case EMurimPlaytestKind::Measure:
            return TEXT("Measure");
        default:
            return TEXT("Assert");
    }
}

const TCHAR* SeasonName(Murim::ESeason Season)
{
    static const TCHAR* const Names[] = {TEXT("Spring"), TEXT("Summer"), TEXT("Autumn"), TEXT("Winter")};
    const int32 Idx = static_cast<int32>(Season);
    return (Idx >= 0 && Idx < 4) ? Names[Idx] : TEXT("Spring");
}

const TCHAR* WeatherName(Murim::EWeather Weather)
{
    static const TCHAR* const Names[] = {TEXT("Clear"), TEXT("Overcast"), TEXT("Rain"), TEXT("Mist"), TEXT("Snow")};
    const int32 Idx = static_cast<int32>(Weather);
    return (Idx >= 0 && Idx < 5) ? Names[Idx] : TEXT("Clear");
}

const TCHAR* SpeedName(Murim::EClockSpeed Speed)
{
    static const TCHAR* const Names[] = {TEXT("Ordinary"), TEXT("Fast"), TEXT("Fastest")};
    const int32 Idx = static_cast<int32>(Speed);
    return (Idx >= 0 && Idx < 3) ? Names[Idx] : TEXT("Ordinary");
}
} // namespace

FMurimPlaytestScenarioRegistrar::FMurimPlaytestScenarioRegistrar(FMurimPlaytestScenarioDesc Desc)
{
    UMurimPlaytestController::RegisterScenario(MoveTemp(Desc));
}

UMurimPlaytestController::UMurimPlaytestController(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
}

UMurimPlaytestController::~UMurimPlaytestController()
{
    TeardownControllerResources();
}

TArray<FMurimPlaytestScenarioDesc>& UMurimPlaytestController::GetMutableRegistry()
{
    static TArray<FMurimPlaytestScenarioDesc> Registry;
    return Registry;
}

void UMurimPlaytestController::RegisterScenario(FMurimPlaytestScenarioDesc Desc)
{
    TArray<FMurimPlaytestScenarioDesc>& Registry = GetMutableRegistry();
    for (FMurimPlaytestScenarioDesc& Existing : Registry)
    {
        if (Existing.Id.Equals(Desc.Id, ESearchCase::IgnoreCase))
        {
            Existing = MoveTemp(Desc);
            return;
        }
    }
    Registry.Add(MoveTemp(Desc));
}

const TArray<FMurimPlaytestScenarioDesc>& UMurimPlaytestController::GetRegisteredScenarios()
{
    return GetMutableRegistry();
}

TArray<FMurimPlaytestScenarioDesc> UMurimPlaytestController::SelectScenarios(const FString& FilterExpr,
                                                                             bool bIncludePass2)
{
    TArray<FString> Tokens;
    if (!FilterExpr.IsEmpty())
    {
        FilterExpr.ParseIntoArray(Tokens, TEXT(","), true);
        for (FString& Tok : Tokens)
        {
            Tok.TrimStartAndEndInline();
        }
        Tokens.RemoveAll([](const FString& S) { return S.IsEmpty(); });
    }

    TArray<FMurimPlaytestScenarioDesc> Selected;
    for (const FMurimPlaytestScenarioDesc& Desc : GetMutableRegistry())
    {
        if (Tokens.Num() == 0)
        {
            if (bIncludePass2 || Desc.Pass == EMurimPlaytestPass::Pass1_Main)
            {
                Selected.Add(Desc);
            }
            continue;
        }

        bool bMatched = false;
        for (const FString& Tok : Tokens)
        {
            if (Desc.Id.Equals(Tok, ESearchCase::IgnoreCase) || Desc.Name.Contains(Tok, ESearchCase::IgnoreCase))
            {
                bMatched = true;
                break;
            }
        }
        if (bMatched)
        {
            Selected.Add(Desc);
        }
    }

    Selected.Sort(
        [](const FMurimPlaytestScenarioDesc& A, const FMurimPlaytestScenarioDesc& B)
        {
            if (A.Pass1Order != B.Pass1Order)
            {
                return A.Pass1Order < B.Pass1Order;
            }
            return A.Id < B.Id;
        });

    return Selected;
}

void UMurimPlaytestController::OnInit()
{
    Super::OnInit();

    const TCHAR* CmdLine = FCommandLine::Get();
    FParse::Value(CmdLine, TEXT("MurimPlaytestOutDir="), OutDir);
    if (OutDir.IsEmpty())
    {
        OutDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Verify"), TEXT("local-playtest"));
    }
    FPaths::NormalizeDirectoryName(OutDir);
    CapturesDir = FPaths::Combine(OutDir, TEXT("captures"));
    MetricsDir = FPaths::Combine(OutDir, TEXT("metrics"));

    if (!FParse::Value(CmdLine, TEXT("MurimPlaytestFilter="), FilterExpr))
    {
        FParse::Value(CmdLine, TEXT("filter="), FilterExpr);
    }
    FParse::Value(CmdLine, TEXT("MurimPlaytestTag="), RunTag);
    if (RunTag.IsEmpty())
    {
        RunTag = FString::Printf(TEXT("pid_%u"), FPlatformProcess::GetCurrentProcessId());
    }

    FString ModeStr;
    FParse::Value(CmdLine, TEXT("MurimPlaytestMode="), ModeStr);
    bPt25Mode = ModeStr.Equals(TEXT("PT25"), ESearchCase::IgnoreCase) ||
                FilterExpr.Equals(TEXT("PT-25"), ESearchCase::IgnoreCase);
    bRequireScenarios = FParse::Param(CmdLine, TEXT("MurimPlaytestRequireScenarios"));
    bStopOnFail = FParse::Param(CmdLine, TEXT("MurimPlaytestStopOnFail"));

    IFileManager::Get().MakeDirectory(*OutDir, true);
    IFileManager::Get().MakeDirectory(*CapturesDir, true);
    IFileManager::Get().MakeDirectory(*MetricsDir, true);

    InstallLogMonitor();

    QueuedScenarios = SelectScenarios(FilterExpr, bPt25Mode);
    ActiveScenarioIndex = (QueuedScenarios.Num() > 0) ? 0 : -1;
    bActiveScenarioStarted = false;
    bFinishedSession = false;
    LastWallTimeSeconds = FPlatformTime::Seconds();

    UE_LOG(LogMurim, Log, TEXT("MurimPlaytestController initialized (Scenarios=%d, Filter=%s, Tag=%s)"),
           QueuedScenarios.Num(), FilterExpr.IsEmpty() ? TEXT("all") : *FilterExpr, *RunTag);

    FrameTickerHandle = FTSTicker::GetCoreTicker().AddTicker(
        FTickerDelegate::CreateUObject(this, &UMurimPlaytestController::HandleFrameTick), 0.0f);
}

void UMurimPlaytestController::OnTick(float TimeDelta)
{
    Super::OnTick(TimeDelta);
    MarkHeartbeatActive(TEXT("MurimPlaytest active"));
}

void UMurimPlaytestController::BeginDestroy()
{
    TeardownControllerResources();
    Super::BeginDestroy();
}

void UMurimPlaytestController::TeardownControllerResources()
{
    if (FrameTickerHandle.IsValid())
    {
        FTSTicker::GetCoreTicker().RemoveTicker(FrameTickerHandle);
        FrameTickerHandle.Reset();
    }
    if (ScreenshotCapturedHandle.IsValid())
    {
        UGameViewportClient::OnScreenshotCaptured().Remove(ScreenshotCapturedHandle);
        ScreenshotCapturedHandle.Reset();
    }
    Telemetry.StopRecording();
    RemoveLogMonitor();
}

void UMurimPlaytestController::InstallLogMonitor()
{
    if (!LogMonitor.IsValid() && GLog)
    {
        LogMonitor = MakeUnique<FMurimPlaytestLogMonitor>();
        GLog->AddOutputDevice(LogMonitor.Get());
    }
}

void UMurimPlaytestController::RemoveLogMonitor()
{
    if (LogMonitor.IsValid())
    {
        if (GLog)
        {
            GLog->RemoveOutputDevice(LogMonitor.Get());
        }
        LogMonitor.Reset();
    }
}

bool UMurimPlaytestController::HandleFrameTick(float DeltaTime)
{
    (void)DeltaTime;
    if (bFinishedSession)
    {
        return false;
    }

    const double NowWall = FPlatformTime::Seconds();
    const double WallDelta = FMath::Max(0.0, NowWall - LastWallTimeSeconds);
    LastWallTimeSeconds = NowWall;

    if (bCapturePending && (NowWall - CaptureRequestWallSeconds) > CaptureTimeoutSeconds)
    {
        if (ScreenshotCapturedHandle.IsValid())
        {
            UGameViewportClient::OnScreenshotCaptured().Remove(ScreenshotCapturedHandle);
            ScreenshotCapturedHandle.Reset();
        }
        bCapturePending = false;
        bLastCaptureSucceeded = false;
        AddError(FString::Printf(TEXT("Capture timed out: %s"), *FPaths::GetCleanFilename(PendingCapturePath)));
    }

    if (Telemetry.IsRecording())
    {
        Telemetry.RecordFrame(WallDelta);
    }

    AdvanceScenarioStateMachine(WallDelta);
    return !bFinishedSession;
}

void UMurimPlaytestController::AdvanceScenarioStateMachine(double WallDeltaSeconds)
{
    UWorld* World = GetWorld();
    UMurimShellSubsystem* ShellSub = GetShellSubsystem();
    if (!World || !ShellSub)
    {
        return;
    }

    if (QueuedScenarios.Num() == 0)
    {
        if (bPt25Mode)
        {
            if (!ShellSub->IsValleyRevealed())
            {
                BootWaitSeconds += WallDeltaSeconds;
                if (BootWaitSeconds < BootRevealTimeoutSeconds)
                {
                    return;
                }
            }
            const FString FileName = FString::Printf(TEXT("pt25_%s.json"), *RunTag);
            ExportSeedScheduleJson(FileName);
            FinishPlaytestSession();
            return;
        }

        if (bRequireScenarios)
        {
            UE_LOG(LogMurim, Error, TEXT("MurimPlaytestController: 0 scenarios matched filter '%s'."), *FilterExpr);
            WriteResultsManifest();
            bFinishedSession = true;
            TeardownControllerResources();
            EndTest(1);
            return;
        }

        UE_LOG(LogMurim, Display, TEXT("MurimPlaytestController: 0 scenarios registered; completing cleanly."));
        FinishPlaytestSession();
        return;
    }

    if (ActiveScenarioIndex < 0 || ActiveScenarioIndex >= QueuedScenarios.Num())
    {
        FinishPlaytestSession();
        return;
    }

    const FMurimPlaytestScenarioDesc& Desc = QueuedScenarios[ActiveScenarioIndex];
    if (!bActiveScenarioStarted)
    {
        if (!Desc.bRunDuringBoot && !ShellSub->IsValleyRevealed())
        {
            if (!ShellSub->IsBootActive() && !World->GetMapName().Contains(TEXT("Boot")))
            {
                ShellSub->BindRevealedWorldForTest(World);
            }
            else
            {
                BootWaitSeconds += WallDeltaSeconds;
                if (BootWaitSeconds > BootRevealTimeoutSeconds)
                {
                    CurrentScenarioErrors.Reset();
                    CurrentScenarioInfos.Reset();
                    ScenarioCapturedPaths.Reset();
                    CurrentMetricsCsvPath.Reset();
                    CurrentSummaryJsonPath.Reset();
                    ScenarioStartWallSeconds = FPlatformTime::Seconds();
                    AddError(TEXT("Timed out waiting for Boot -> HomeValley reveal."));
                    FinalizeCurrentScenario(false);
                }
                return;
            }
        }

        CurrentScenarioErrors.Reset();
        CurrentScenarioInfos.Reset();
        ScenarioCapturedPaths.Reset();
        CurrentMetricsCsvPath.Reset();
        CurrentSummaryJsonPath.Reset();
        ScenarioStartWallSeconds = FPlatformTime::Seconds();

        if (!Desc.CreateRunner)
        {
            AddError(FString::Printf(TEXT("Scenario %s has null CreateRunner."), *Desc.Id));
            FinalizeCurrentScenario(false);
            return;
        }

        ActiveRunner = Desc.CreateRunner();
        bActiveScenarioStarted = true;
        ActiveRunner->Start(*this);
        return;
    }

    if (!ActiveRunner.IsValid())
    {
        FinalizeCurrentScenario(false);
        return;
    }

    const EMurimPlaytestStatus Status = ActiveRunner->Tick(*this, static_cast<float>(WallDeltaSeconds));
    if (Status == EMurimPlaytestStatus::Passed)
    {
        FinalizeCurrentScenario(!HasErrors());
    }
    else if (Status == EMurimPlaytestStatus::Failed)
    {
        FinalizeCurrentScenario(false);
    }
}

void UMurimPlaytestController::FinalizeCurrentScenario(bool bPassed)
{
    const FMurimPlaytestScenarioDesc& Desc = QueuedScenarios[ActiveScenarioIndex];
    const double Duration = FMath::Max(0.0, FPlatformTime::Seconds() - ScenarioStartWallSeconds);

    if (Telemetry.IsRecording())
    {
        FMurimPerfSummary UnusedSummary;
        StopTelemetryAndWrite(UnusedSummary);
    }

    FScenarioResultRecord Record;
    Record.Id = Desc.Id;
    Record.Name = Desc.Name;
    Record.Kind = Desc.Kind;
    Record.bPassed = bPassed && !HasErrors();
    Record.DurationSeconds = Duration;
    Record.Errors = CurrentScenarioErrors;
    Record.Infos = CurrentScenarioInfos;
    Record.Captures = ScenarioCapturedPaths;
    Record.MetricsCsvPath = CurrentMetricsCsvPath;
    Record.SummaryJsonPath = CurrentSummaryJsonPath;
    CompletedResults.Add(MoveTemp(Record));

    UE_LOG(LogMurim, Log, TEXT("Playtest %s (%s): %s in %.2fs"), *Desc.Id, *Desc.Name,
           (bPassed && !HasErrors()) ? TEXT("PASS") : TEXT("FAIL"), Duration);

    ActiveRunner.Reset();
    bActiveScenarioStarted = false;
    ++ActiveScenarioIndex;

    if ((!bPassed || HasErrors()) && bStopOnFail)
    {
        FinishPlaytestSession();
    }
}

void UMurimPlaytestController::FinishPlaytestSession()
{
    if (bFinishedSession)
    {
        return;
    }
    bFinishedSession = true;

    bool bAllPassed = true;
    for (const FScenarioResultRecord& Rec : CompletedResults)
    {
        if (!Rec.bPassed)
        {
            bAllPassed = false;
            break;
        }
    }

    WriteResultsManifest();
    TeardownControllerResources();

    const int32 ExitCode = bAllPassed ? 0 : 1;
    EndTest(ExitCode);
}

void UMurimPlaytestController::WriteResultsManifest() const
{
    TSharedRef<FJsonObject> RootObj = MakeShared<FJsonObject>();
    TArray<TSharedPtr<FJsonValue>> ResultsArr;
    int32 PassedCount = 0;
    int32 FailedCount = 0;

    for (const FScenarioResultRecord& Rec : CompletedResults)
    {
        if (Rec.bPassed)
        {
            ++PassedCount;
        }
        else
        {
            ++FailedCount;
        }

        TSharedRef<FJsonObject> ItemObj = MakeShared<FJsonObject>();
        ItemObj->SetStringField(TEXT("id"), Rec.Id);
        ItemObj->SetStringField(TEXT("name"), Rec.Name);
        ItemObj->SetStringField(TEXT("kind"), KindToString(Rec.Kind));
        ItemObj->SetStringField(TEXT("status"), Rec.bPassed ? TEXT("PASS") : TEXT("FAIL"));
        ItemObj->SetNumberField(TEXT("duration_s"), Rec.DurationSeconds);
        if (!Rec.MetricsCsvPath.IsEmpty())
        {
            ItemObj->SetStringField(TEXT("metrics_csv"), FPaths::GetCleanFilename(Rec.MetricsCsvPath));
        }
        if (!Rec.SummaryJsonPath.IsEmpty())
        {
            ItemObj->SetStringField(TEXT("summary_json"), FPaths::GetCleanFilename(Rec.SummaryJsonPath));
        }

        TArray<TSharedPtr<FJsonValue>> CapturesArr;
        for (const FString& CapPath : Rec.Captures)
        {
            CapturesArr.Add(MakeShared<FJsonValueString>(FPaths::GetCleanFilename(CapPath)));
        }
        ItemObj->SetArrayField(TEXT("captures"), CapturesArr);

        TArray<TSharedPtr<FJsonValue>> ErrorsArr;
        for (const FString& Err : Rec.Errors)
        {
            ErrorsArr.Add(MakeShared<FJsonValueString>(Err));
        }
        ItemObj->SetArrayField(TEXT("errors"), ErrorsArr);

        TArray<TSharedPtr<FJsonValue>> InfosArr;
        for (const FString& Info : Rec.Infos)
        {
            InfosArr.Add(MakeShared<FJsonValueString>(Info));
        }
        ItemObj->SetArrayField(TEXT("notes"), InfosArr);

        ResultsArr.Add(MakeShared<FJsonValueObject>(ItemObj));
    }

    RootObj->SetNumberField(TEXT("total"), CompletedResults.Num());
    RootObj->SetNumberField(TEXT("passed"), PassedCount);
    RootObj->SetNumberField(TEXT("failed"), FailedCount);
    RootObj->SetBoolField(TEXT("quit_requested_by_scenario"), bQuitRequestedByScenario);
    RootObj->SetArrayField(TEXT("scenarios"), ResultsArr);

    FString JsonStr;
    TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&JsonStr);
    if (FJsonSerializer::Serialize(RootObj, Writer))
    {
        const FString ManifestPath = FPaths::Combine(OutDir, TEXT("playtest_results.json"));
        FFileHelper::SaveStringToFile(JsonStr, *ManifestPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }
}

UWorld* UMurimPlaytestController::GetWorld() const
{
    UWorld* SuperWorld = Super::GetWorld();
    if (SuperWorld)
    {
        return SuperWorld;
    }
    if (GEngine)
    {
        for (const FWorldContext& Ctx : GEngine->GetWorldContexts())
        {
            if (Ctx.WorldType == EWorldType::Game && Ctx.World())
            {
                return Ctx.World();
            }
        }
    }
    return nullptr;
}

UGameInstance* UMurimPlaytestController::GetGameInstance() const
{
    const UWorld* World = GetWorld();
    return World ? World->GetGameInstance() : nullptr;
}

UMurimShellSubsystem* UMurimPlaytestController::GetShellSubsystem() const
{
    UGameInstance* GI = GetGameInstance();
    return GI ? GI->GetSubsystem<UMurimShellSubsystem>() : nullptr;
}

UMurimWorldSubsystem* UMurimPlaytestController::GetWorldSubsystem() const
{
    const UWorld* World = GetWorld();
    return World ? World->GetSubsystem<UMurimWorldSubsystem>() : nullptr;
}

AMurimPlayerController* UMurimPlaytestController::GetPlayerController() const
{
    const UWorld* World = GetWorld();
    return World ? Cast<AMurimPlayerController>(World->GetFirstPlayerController()) : nullptr;
}

AMurimCameraPawn* UMurimPlaytestController::GetCameraPawn() const
{
    const AMurimPlayerController* PC = GetPlayerController();
    return PC ? Cast<AMurimCameraPawn>(PC->GetPawn()) : nullptr;
}

AMurimSkyDirector* UMurimPlaytestController::GetSkyDirector() const
{
    UWorld* World = GetWorld();
    if (!World)
    {
        return nullptr;
    }
    for (TActorIterator<AMurimSkyDirector> It(World); It; ++It)
    {
        if (*It)
        {
            return *It;
        }
    }
    return nullptr;
}

void UMurimPlaytestController::InjectKeyInput(const FKey& Key, bool bPressed)
{
    if (AMurimPlayerController* PC = GetPlayerController())
    {
        PC->InjectKeyInput(Key, bPressed);
    }
}

void UMurimPlaytestController::InjectWheelNotches(float Notches)
{
    if (AMurimPlayerController* PC = GetPlayerController())
    {
        PC->InjectWheelNotches(Notches);
    }
}

void UMurimPlaytestController::SetSimulatedCursorPosition(const FVector2D& ViewportPos)
{
    if (AMurimPlayerController* PC = GetPlayerController())
    {
        PC->SetSimulatedCursorPosition(ViewportPos);
    }
}

void UMurimPlaytestController::ClearSimulatedCursorPosition()
{
    if (AMurimPlayerController* PC = GetPlayerController())
    {
        PC->ClearSimulatedCursorPosition();
    }
}

void UMurimPlaytestController::SetOrbitHeld(bool bHeld)
{
    if (AMurimPlayerController* PC = GetPlayerController())
    {
        PC->SetOrbitHeldForTest(bHeld);
    }
}

void UMurimPlaytestController::InjectOrbitRawMouseDelta(const FVector2D& DeltaCounts)
{
    if (AMurimPlayerController* PC = GetPlayerController())
    {
        PC->InjectOrbitRawMouseDelta(DeltaCounts);
    }
}

bool UMurimPlaytestController::SimulateWidgetClick(FName ButtonName)
{
    UMurimShellSubsystem* ShellSub = GetShellSubsystem();
    return ShellSub && ShellSub->SimulateWidgetClick(ButtonName);
}

void UMurimPlaytestController::SimulateWindowFocusChange(bool bFocused)
{
    if (UMurimShellSubsystem* ShellSub = GetShellSubsystem())
    {
        ShellSub->SimulateWindowFocusChange(bFocused);
    }
}

FMurimCameraRigSnapshot UMurimPlaytestController::GetCameraRigSnapshot() const
{
    const UMurimShellSubsystem* ShellSub = GetShellSubsystem();
    return ShellSub ? ShellSub->GetCameraRigSnapshot() : FMurimCameraRigSnapshot();
}

FMurimClockPanelSnapshot UMurimPlaytestController::GetClockPanelSnapshot() const
{
    const UMurimShellSubsystem* ShellSub = GetShellSubsystem();
    return ShellSub ? ShellSub->GetClockPanelSnapshot() : FMurimClockPanelSnapshot();
}

FMurimKeyRefSnapshot UMurimPlaytestController::GetKeyRefSnapshot() const
{
    const UMurimShellSubsystem* ShellSub = GetShellSubsystem();
    return ShellSub ? ShellSub->GetKeyRefSnapshot() : FMurimKeyRefSnapshot();
}

FMurimEscMenuSnapshot UMurimPlaytestController::GetEscMenuSnapshot() const
{
    const UMurimShellSubsystem* ShellSub = GetShellSubsystem();
    return ShellSub ? ShellSub->GetEscMenuSnapshot() : FMurimEscMenuSnapshot();
}

FMurimWorldStateSnapshot UMurimPlaytestController::GetWorldStateSnapshot() const
{
    const UMurimShellSubsystem* ShellSub = GetShellSubsystem();
    return ShellSub ? ShellSub->GetWorldStateSnapshot() : FMurimWorldStateSnapshot();
}

bool UMurimPlaytestController::SetDeterministicCameraAndWorld(const FMurimCameraPoseSpec& Pose, int32 TickOfDay,
                                                            Murim::ESeason Season, Murim::EWeather Weather,
                                                            int32 WetPpm, int32 SnowPpm, int64 Year, int32 Day,
                                                            bool bPauseClock, bool bImmediateWeather)
{
    UMurimShellSubsystem* ShellSub = GetShellSubsystem();
    return ShellSub &&
           ShellSub->SetDeterministicCameraAndWorld(Pose, TickOfDay, Season, Weather, WetPpm, SnowPpm, Year, Day,
                                                    bPauseClock, bImmediateWeather);
}

bool UMurimPlaytestController::RequestCapture(const FString& CaptureName)
{
    if (bCapturePending)
    {
        return false;
    }

    IFileManager::Get().MakeDirectory(*CapturesDir, true);
    const FString CleanName = CaptureName.EndsWith(TEXT(".png"), ESearchCase::IgnoreCase)
                                  ? CaptureName
                                  : (CaptureName + TEXT(".png"));
    PendingCapturePath = FPaths::Combine(CapturesDir, CleanName);
    bLastCaptureSucceeded = false;
    LastCapturedPixels.Reset();

    if (ScreenshotCapturedHandle.IsValid())
    {
        UGameViewportClient::OnScreenshotCaptured().Remove(ScreenshotCapturedHandle);
        ScreenshotCapturedHandle.Reset();
    }

    ScreenshotCapturedHandle = UGameViewportClient::OnScreenshotCaptured().AddUObject(
        this, &UMurimPlaytestController::HandleScreenshotCaptured);

    bCapturePending = true;
    CaptureRequestWallSeconds = FPlatformTime::Seconds();
    FScreenshotRequest::RequestScreenshot(PendingCapturePath, true, false);
    return true;
}

void UMurimPlaytestController::HandleScreenshotCaptured(int32 Width, int32 Height, const TArray<FColor>& Colors)
{
    if (ScreenshotCapturedHandle.IsValid())
    {
        UGameViewportClient::OnScreenshotCaptured().Remove(ScreenshotCapturedHandle);
        ScreenshotCapturedHandle.Reset();
    }

    bool bSaved = false;
    if (Width > 0 && Height > 0 && Colors.Num() >= Width * Height)
    {
        if (Width == CaptureWidthPx && Height == CaptureHeightPx)
        {
            LastCapturedPixels = Colors;
        }
        else
        {
            FImageUtils::ImageResize(Width, Height, Colors, CaptureWidthPx, CaptureHeightPx, LastCapturedPixels, true,
                                     true);
        }

        if (LastCapturedPixels.Num() == CaptureWidthPx * CaptureHeightPx)
        {
            const FImageView View(LastCapturedPixels.GetData(), CaptureWidthPx, CaptureHeightPx,
                                  ERawImageFormat::BGRA8);
            bSaved = FImageUtils::SaveImageByExtension(*PendingCapturePath, View);
        }
    }

    bLastCaptureSucceeded = bSaved;
    bCapturePending = false;
    if (bSaved)
    {
        ScenarioCapturedPaths.Add(PendingCapturePath);
    }
    else
    {
        AddError(FString::Printf(TEXT("Failed to save 1920x1080 capture: %s"),
                                 *FPaths::GetCleanFilename(PendingCapturePath)));
    }
}

void UMurimPlaytestController::StartTelemetry(const FString& ScenarioId, double WarmupSeconds)
{
    Telemetry.BeginRecording(ScenarioId, WarmupSeconds);
}

bool UMurimPlaytestController::StopTelemetryAndWrite(FMurimPerfSummary& OutSummary)
{
    Telemetry.StopRecording();
    const bool bOk =
        Telemetry.WriteCsvAndSummaryJson(MetricsDir, CurrentMetricsCsvPath, CurrentSummaryJsonPath, OutSummary);
    if (!bOk)
    {
        AddError(TEXT("Failed to write telemetry CSV/JSON output."));
    }
    return bOk;
}

int32 UMurimPlaytestController::GetCapturedErrorCount() const
{
    return LogMonitor.IsValid() ? LogMonitor->GetErrorCount() : 0;
}

int32 UMurimPlaytestController::GetCapturedEnsureCount() const
{
    return LogMonitor.IsValid() ? LogMonitor->GetEnsureCount() : 0;
}

const TArray<FString>& UMurimPlaytestController::GetCapturedLogErrors() const
{
    static const TArray<FString> Empty;
    return LogMonitor.IsValid() ? LogMonitor->GetCapturedErrors() : Empty;
}

const TArray<FString>& UMurimPlaytestController::GetCapturedMurimLogs() const
{
    static const TArray<FString> Empty;
    return LogMonitor.IsValid() ? LogMonitor->GetCapturedMurimLogs() : Empty;
}

bool UMurimPlaytestController::ExportSeedScheduleJson(const FString& FileName, FString* OutJsonPath) const
{
    const UMurimWorldSubsystem* WorldSub = GetWorldSubsystem();
    if (!WorldSub)
    {
        return false;
    }

    TArray<FString> Spells;
    const FString ScheduleHash = WorldSub->Compute30DayWeatherScheduleHash(&Spells);
    const Murim::FCalendarDate Date = WorldSub->GetDate();
    const Murim::FWeatherSample Weather = WorldSub->GetWeather();

    TArray<FString> SaveFiles;
    const FString SaveDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"));
    IFileManager::Get().FindFilesRecursive(SaveFiles, *SaveDir, TEXT("*.sav"), true, false);

    TSharedRef<FJsonObject> RootObj = MakeShared<FJsonObject>();
    RootObj->SetNumberField(TEXT("seed"), WorldSub->GetSeed());
    RootObj->SetNumberField(TEXT("year"), static_cast<double>(Date.Year));
    RootObj->SetStringField(TEXT("season"), SeasonName(Date.Season));
    RootObj->SetNumberField(TEXT("day"), Date.Day);
    RootObj->SetNumberField(TEXT("tick_of_day"), Date.TickOfDay);
    RootObj->SetStringField(TEXT("weather"), WeatherName(Weather.Current));
    RootObj->SetStringField(TEXT("speed"), SpeedName(WorldSub->GetSpeed()));
    RootObj->SetStringField(TEXT("schedule_hash_30d"), ScheduleHash);
    RootObj->SetNumberField(TEXT("save_file_count"), SaveFiles.Num());

    TArray<TSharedPtr<FJsonValue>> SpellArray;
    for (const FString& Spell : Spells)
    {
        SpellArray.Add(MakeShared<FJsonValueString>(Spell));
    }
    RootObj->SetArrayField(TEXT("spells_30d"), SpellArray);

    FString JsonStr;
    TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&JsonStr);
    if (!FJsonSerializer::Serialize(RootObj, Writer))
    {
        return false;
    }

    const FString CleanFile = FileName.EndsWith(TEXT(".json"), ESearchCase::IgnoreCase)
                                  ? FileName
                                  : (FileName + TEXT(".json"));
    const FString FullPath = FPaths::Combine(OutDir, CleanFile);
    if (OutJsonPath)
    {
        *OutJsonPath = FullPath;
    }
    return FFileHelper::SaveStringToFile(JsonStr, *FullPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

void UMurimPlaytestController::AddError(const FString& Message)
{
    CurrentScenarioErrors.Add(Message);
    UE_LOG(LogMurim, Error, TEXT("Playtest assertion failed: %s"), *Message);
}

void UMurimPlaytestController::AddInfo(const FString& Message)
{
    CurrentScenarioInfos.Add(Message);
    UE_LOG(LogMurim, Log, TEXT("Playtest note: %s"), *Message);
}

#endif // !UE_BUILD_SHIPPING
