#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

#include "Camera/MurimCameraPawn.h"
#include "InputCoreTypes.h"
#include "Sim/MurimSimTypes.h"
#include "Templates/Function.h"
#include "UI/MurimClockPanel.h"
#include "UI/MurimEscMenu.h"
#include "UI/MurimKeyReference.h"
#include "World/MurimWorldSubsystem.h"

class AMurimCameraPawn;
class AMurimPlayerController;
class AMurimSkyDirector;
class UGameInstance;
class UMurimShellSubsystem;
class UMurimWorldSubsystem;
class UWorld;

enum class EMurimPlaytestKind : uint8
{
    Assert = 0,
    Capture = 1,
    Measure = 2
};

enum class EMurimPlaytestPass : uint8
{
    Pass1_Main = 0,
    Pass2_SeedIsolation = 1
};

enum class EMurimPlaytestStatus : uint8
{
    Running = 0,
    Passed = 1,
    Failed = 2
};

struct MURIMGAME_API FMurimPerfSummary
{
    FString ScenarioId;
    int32 SampleCount = 0;
    double WarmupSeconds = 0.0;
    double AvgMs = 0.0;
    double P99Ms = 0.0;
    double MaxMs = 0.0;
    int32 HitchCount = 0;
    int32 PeakDraws = 0;
    double MemDriftMiB = 0.0;
    double PeakVramMiB = 0.0;
    double AvgGameMs = 0.0;
    double AvgRenderMs = 0.0;
    double AvgGpuMs = 0.0;
};

class MURIMGAME_API FMurimPlaytestContext
{
public:
    virtual ~FMurimPlaytestContext() = default;

    virtual UWorld* GetWorld() const = 0;
    virtual UGameInstance* GetGameInstance() const = 0;
    virtual UMurimShellSubsystem* GetShellSubsystem() const = 0;
    virtual UMurimWorldSubsystem* GetWorldSubsystem() const = 0;
    virtual AMurimPlayerController* GetPlayerController() const = 0;
    virtual AMurimCameraPawn* GetCameraPawn() const = 0;
    virtual AMurimSkyDirector* GetSkyDirector() const = 0;

    virtual FString GetOutDir() const = 0;
    virtual FString GetCapturesDir() const = 0;
    virtual FString GetMetricsDir() const = 0;
    virtual FString GetRunTag() const = 0;

    /** Input injectors (§3.4.3). */
    virtual void InjectKeyInput(const FKey& Key, bool bPressed) = 0;
    virtual void InjectWheelNotches(float Notches) = 0;
    virtual void SetSimulatedCursorPosition(const FVector2D& ViewportPos) = 0;
    virtual void ClearSimulatedCursorPosition() = 0;
    virtual void SetOrbitHeld(bool bHeld) = 0;
    virtual void InjectOrbitRawMouseDelta(const FVector2D& DeltaCounts) = 0;
    virtual bool SimulateWidgetClick(FName ButtonName) = 0;
    virtual void SimulateWindowFocusChange(bool bFocused) = 0;

    /** State readers & deterministic world/camera setup (§3.4.3). */
    virtual FMurimCameraRigSnapshot GetCameraRigSnapshot() const = 0;
    virtual FMurimClockPanelSnapshot GetClockPanelSnapshot() const = 0;
    virtual FMurimKeyRefSnapshot GetKeyRefSnapshot() const = 0;
    virtual FMurimEscMenuSnapshot GetEscMenuSnapshot() const = 0;
    virtual FMurimWorldStateSnapshot GetWorldStateSnapshot() const = 0;
    virtual bool SetDeterministicCameraAndWorld(const FMurimCameraPoseSpec& Pose, int32 TickOfDay,
                                                Murim::ESeason Season, Murim::EWeather Weather, int32 WetPpm,
                                                int32 SnowPpm, int64 Year = 1, int32 Day = 1, bool bPauseClock = true,
                                                bool bImmediateWeather = true) = 0;

    /** Deterministic 1920x1080 PNG viewport capture (§3.4.3). */
    virtual bool RequestCapture(const FString& CaptureName) = 0;
    virtual bool IsCapturePending() const = 0;
    virtual bool DidLastCaptureSucceed() const = 0;
    virtual const TArray<FColor>& GetLastCapturedPixels() const = 0;
    virtual const TArray<FString>& GetCapturedPaths() const = 0;

    /** Performance CSV & summary JSON telemetry (§3.4.3). */
    virtual void StartTelemetry(const FString& ScenarioId, double WarmupSeconds = 0.0) = 0;
    virtual bool StopTelemetryAndWrite(FMurimPerfSummary& OutSummary) = 0;

    /** Log audit & PT-25 seed schedule export (§6.5). */
    virtual int32 GetCapturedErrorCount() const = 0;
    virtual int32 GetCapturedEnsureCount() const = 0;
    virtual const TArray<FString>& GetCapturedLogErrors() const = 0;
    virtual const TArray<FString>& GetCapturedMurimLogs() const = 0;
    virtual bool ExportSeedScheduleJson(const FString& FileName, FString* OutJsonPath = nullptr) const = 0;

    /** Assertion & lifecycle reporting. */
    virtual void AddError(const FString& Message) = 0;
    virtual void AddInfo(const FString& Message) = 0;
    virtual bool HasErrors() const = 0;
    virtual void NotifyQuitRequestedByScenario() = 0;

    bool ExpectTrue(bool bCond, const FString& What)
    {
        if (!bCond)
        {
            AddError(What);
        }
        return bCond;
    }

    bool ExpectNear(double Actual, double Expected, double Tolerance, const FString& What)
    {
        if (FMath::Abs(Actual - Expected) > Tolerance)
        {
            AddError(FString::Printf(TEXT("%s (actual=%.6f expected=%.6f tol=%.6f)"), *What, Actual, Expected,
                                     Tolerance));
            return false;
        }
        return true;
    }
};

class MURIMGAME_API IMurimPlaytestRunner
{
public:
    virtual ~IMurimPlaytestRunner() = default;
    virtual void Start(FMurimPlaytestContext& Ctx) = 0;
    virtual EMurimPlaytestStatus Tick(FMurimPlaytestContext& Ctx, float DeltaTime) = 0;
};

struct MURIMGAME_API FMurimPlaytestScenarioDesc
{
    FString Id;
    FString Name;
    EMurimPlaytestKind Kind = EMurimPlaytestKind::Assert;
    EMurimPlaytestPass Pass = EMurimPlaytestPass::Pass1_Main;
    int32 Pass1Order = 0;
    bool bRunDuringBoot = false;
    TFunction<TSharedRef<IMurimPlaytestRunner>()> CreateRunner;
};

#endif // !UE_BUILD_SHIPPING
