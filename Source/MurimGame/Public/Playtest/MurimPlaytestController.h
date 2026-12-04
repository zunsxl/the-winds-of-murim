#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

#include "Containers/Ticker.h"
#include "GauntletTestController.h"
#include "Playtest/MurimPlaytestTelemetry.h"
#include "Playtest/MurimPlaytestTypes.h"
#include "UObject/IntrinsicClassFwd.h"
#include "UObject/ObjectMacros.h"

UE_DEFINE_INTRINSIC_CLASS_CONSTINIT_ACCESSOR(UMurimPlaytestController, MURIMGAME_API);

struct FMurimPlaytestScenarioRegistrar
{
    explicit FMurimPlaytestScenarioRegistrar(FMurimPlaytestScenarioDesc Desc);
};

#define MURIM_PLAYTEST_CONCAT_INNER(A, B) A##B
#define MURIM_PLAYTEST_CONCAT(A, B) MURIM_PLAYTEST_CONCAT_INNER(A, B)

#define REGISTER_MURIM_PLAYTEST(IdLiteral, NameLiteral, KindEnum, PassEnum, OrderInt, RunDuringBootBool, FactoryExpr) \
    static FMurimPlaytestScenarioRegistrar MURIM_PLAYTEST_CONCAT(GMurimPlaytestReg_, __LINE__)(                         \
        FMurimPlaytestScenarioDesc{IdLiteral, NameLiteral, KindEnum, PassEnum, OrderInt, RunDuringBootBool,           \
                                   FactoryExpr});

/**
 * Non-Shipping Gauntlet test controller owning the static PT-1..PT-30 scenario registry
 * (independent of WITH_DEV_AUTOMATION_TESTS), frame-accurate scenario execution,
 * CSV/JSON performance telemetry, and deterministic 1920x1080 PNG viewport captures (§3.4.3).
 */
class MURIMGAME_API UMurimPlaytestController : public UGauntletTestController, public FMurimPlaytestContext
{
    DECLARE_CASTED_CLASS_INTRINSIC_NO_CTOR(UMurimPlaytestController, UGauntletTestController, CLASS_Transient,
                                           TEXT("/Script/MurimGame"), CASTCLASS_None, NO_API)

public:
    explicit UMurimPlaytestController(const FObjectInitializer& ObjectInitializer);
    virtual ~UMurimPlaytestController() override;

    /** Static scenario registry owned by UMurimPlaytestController (§3.4.3). */
    static void RegisterScenario(FMurimPlaytestScenarioDesc Desc);
    static const TArray<FMurimPlaytestScenarioDesc>& GetRegisteredScenarios();
    static TArray<FMurimPlaytestScenarioDesc> SelectScenarios(const FString& FilterExpr, bool bIncludePass2);

    // UGauntletTestController overrides
    virtual void OnInit() override;
    virtual void OnTick(float TimeDelta) override;
    virtual void BeginDestroy() override;

    // FMurimPlaytestContext interface
    virtual UWorld* GetWorld() const override;
    virtual UGameInstance* GetGameInstance() const override;
    virtual UMurimShellSubsystem* GetShellSubsystem() const override;
    virtual UMurimWorldSubsystem* GetWorldSubsystem() const override;
    virtual AMurimPlayerController* GetPlayerController() const override;
    virtual AMurimCameraPawn* GetCameraPawn() const override;
    virtual AMurimSkyDirector* GetSkyDirector() const override;

    virtual FString GetOutDir() const override
    {
        return OutDir;
    }
    virtual FString GetCapturesDir() const override
    {
        return CapturesDir;
    }
    virtual FString GetMetricsDir() const override
    {
        return MetricsDir;
    }
    virtual FString GetRunTag() const override
    {
        return RunTag;
    }

    virtual void InjectKeyInput(const FKey& Key, bool bPressed) override;
    virtual void InjectWheelNotches(float Notches) override;
    virtual void SetSimulatedCursorPosition(const FVector2D& ViewportPos) override;
    virtual void ClearSimulatedCursorPosition() override;
    virtual void SetOrbitHeld(bool bHeld) override;
    virtual void InjectOrbitRawMouseDelta(const FVector2D& DeltaCounts) override;
    virtual bool SimulateWidgetClick(FName ButtonName) override;
    virtual void SimulateWindowFocusChange(bool bFocused) override;

    virtual FMurimCameraRigSnapshot GetCameraRigSnapshot() const override;
    virtual FMurimClockPanelSnapshot GetClockPanelSnapshot() const override;
    virtual FMurimKeyRefSnapshot GetKeyRefSnapshot() const override;
    virtual FMurimEscMenuSnapshot GetEscMenuSnapshot() const override;
    virtual FMurimWorldStateSnapshot GetWorldStateSnapshot() const override;
    virtual bool SetDeterministicCameraAndWorld(const FMurimCameraPoseSpec& Pose,
                                                const FMurimDeterministicWorldSpec& WorldSpec) override;

    virtual bool RequestCapture(const FString& CaptureName) override;
    virtual bool IsCapturePending() const override
    {
        return bCapturePending;
    }
    virtual bool DidLastCaptureSucceed() const override
    {
        return bLastCaptureSucceeded;
    }
    virtual const TArray<FColor>& GetLastCapturedPixels() const override
    {
        return LastCapturedPixels;
    }
    virtual const TArray<FString>& GetCapturedPaths() const override
    {
        return ScenarioCapturedPaths;
    }

    virtual void StartTelemetry(const FString& ScenarioId, double WarmupSeconds = 0.0) override;
    virtual bool StopTelemetryAndWrite(FMurimPerfSummary& OutSummary) override;

    virtual int32 GetCapturedErrorCount() const override;
    virtual int32 GetCapturedEnsureCount() const override;
    virtual const TArray<FString>& GetCapturedLogErrors() const override;
    virtual const TArray<FString>& GetCapturedMurimLogs() const override;
    virtual bool ExportSeedScheduleJson(const FString& FileName, FString* OutJsonPath = nullptr) const override;

    virtual void AddError(const FString& Message) override;
    virtual void AddInfo(const FString& Message) override;
    virtual bool HasErrors() const override
    {
        return CurrentScenarioErrors.Num() > 0;
    }
    virtual void NotifyQuitRequestedByScenario() override
    {
        bQuitRequestedByScenario = true;
    }

private:
    struct FScenarioResultRecord
    {
        FString Id;
        FString Name;
        EMurimPlaytestKind Kind = EMurimPlaytestKind::Assert;
        bool bPassed = false;
        double DurationSeconds = 0.0;
        TArray<FString> Errors;
        TArray<FString> Infos;
        TArray<FString> Captures;
        FString MetricsCsvPath;
        FString SummaryJsonPath;
    };

    bool HandleFrameTick(float DeltaTime);
    void HandleScreenshotCaptured(int32 Width, int32 Height, const TArray<FColor>& Colors);
    void AdvanceScenarioStateMachine(double WallDeltaSeconds);
    void HandleEmptyScenarioQueue(UMurimShellSubsystem& ShellSub, double WallDeltaSeconds);
    void ResetCurrentScenarioState();
    bool WaitForScenarioBootReveal(UWorld& World, UMurimShellSubsystem& ShellSub, double WallDeltaSeconds);
    void TryStartActiveScenario(UWorld& World, UMurimShellSubsystem& ShellSub, double WallDeltaSeconds);
    void FinalizeCurrentScenario(bool bPassed);
    void FinishPlaytestSession();
    TSharedRef<class FJsonObject> BuildScenarioResultJson(const FScenarioResultRecord& Rec) const;
    void WriteResultsManifest() const;
    void TeardownControllerResources();
    void InstallLogMonitor();
    void RemoveLogMonitor();

    static TArray<FMurimPlaytestScenarioDesc>& GetMutableRegistry();

    FString OutDir;
    FString CapturesDir;
    FString MetricsDir;
    FString FilterExpr;
    FString RunTag;
    bool bPt25Mode = false;
    bool bRequireScenarios = false;
    bool bStopOnFail = false;

    TArray<FMurimPlaytestScenarioDesc> QueuedScenarios;
    TArray<FScenarioResultRecord> CompletedResults;
    int32 ActiveScenarioIndex = -1;
    bool bActiveScenarioStarted = false;
    bool bFinishedSession = false;
    bool bQuitRequestedByScenario = false;
    TSharedPtr<IMurimPlaytestRunner> ActiveRunner;

    double LastWallTimeSeconds = 0.0;
    double ScenarioStartWallSeconds = 0.0;
    double BootWaitSeconds = 0.0;

    TArray<FString> CurrentScenarioErrors;
    TArray<FString> CurrentScenarioInfos;
    TArray<FString> ScenarioCapturedPaths;
    FString CurrentMetricsCsvPath;
    FString CurrentSummaryJsonPath;

    FMurimPlaytestTelemetry Telemetry;

    bool bCapturePending = false;
    bool bLastCaptureSucceeded = false;
    double CaptureRequestWallSeconds = 0.0;
    FString PendingCapturePath;
    TArray<FColor> LastCapturedPixels;

    FTSTicker::FDelegateHandle FrameTickerHandle;
    FDelegateHandle ScreenshotCapturedHandle;
    TUniquePtr<class FMurimPlaytestLogMonitor> LogMonitor;
};

#endif // !UE_BUILD_SHIPPING
