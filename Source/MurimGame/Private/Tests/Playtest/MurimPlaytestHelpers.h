#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

#include "Camera/MurimCameraPawn.h"
#include "Camera/MurimCameraRig.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SplineMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInterface.h"
#include "Misc/Paths.h"
#include "MurimCollisionChannels.h"
#include "NiagaraComponent.h"
#include "NiagaraEmitterInstance.h"
#include "NiagaraParameterStore.h"
#include "NiagaraSystemInstance.h"
#include "NiagaraSystemInstanceController.h"
#include "Player/MurimPlayerController.h"
#include "Playtest/MurimPlaytestTypes.h"
#include "RenderingThread.h"
#include "Shell/MurimShellSubsystem.h"
#include "Sky/MurimSkyDirector.h"
#include "TextureResource.h"
#include "UI/MurimClockPanel.h"
#include "UI/MurimEscMenu.h"
#include "UI/MurimKeyReference.h"
#include "UI/MurimLoadingScreen.h"
#include "World/MurimWorldSubsystem.h"

#ifndef REGISTER_MURIM_PLAYTEST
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
#endif

namespace MurimPlaytest
{
inline constexpr double Pi = 3.14159265358979323846;

inline FIntPoint GetLiveViewportSize(const FMurimPlaytestContext& Ctx)
{
    int32 SizeX = 0;
    int32 SizeY = 0;
    if (const AMurimPlayerController* PC = Ctx.GetPlayerController())
    {
        PC->GetViewportSize(SizeX, SizeY);
    }
    return FIntPoint(FMath::Max(640, SizeX), FMath::Max(360, SizeY));
}

inline void CenterSimulatedCursor(FMurimPlaytestContext& Ctx)
{
    const FIntPoint Size = GetLiveViewportSize(Ctx);
    Ctx.SetSimulatedCursorPosition(
        FVector2D(static_cast<double>(Size.X) * 0.5, static_cast<double>(Size.Y) * 0.5));
}

inline void ReleaseAllMovementKeys(FMurimPlaytestContext& Ctx)
{
    static const FKey KeysToRelease[] = {
        EKeys::W,          EKeys::A,    EKeys::S,     EKeys::D,        EKeys::Up,
        EKeys::Down,       EKeys::Left, EKeys::Right, EKeys::Q,        EKeys::E,
        EKeys::LeftShift,  EKeys::RightShift, EKeys::MiddleMouseButton, EKeys::LeftMouseButton,
        EKeys::RightMouseButton,
    };
    for (const FKey& K : KeysToRelease)
    {
        Ctx.InjectKeyInput(K, false);
    }
    Ctx.SetOrbitHeld(false);
    CenterSimulatedCursor(Ctx);
}

inline void ResetCleanPlayingState(FMurimPlaytestContext& Ctx)
{
    ReleaseAllMovementKeys(Ctx);
    if (UMurimShellSubsystem* ShellSub = Ctx.GetShellSubsystem())
    {
        ShellSub->SetExitCallbackForTest(nullptr);
        if (ShellSub->IsEscMenuVisible())
        {
            ShellSub->ResumeFromMenu();
        }
        if (ShellSub->IsKeyReferenceVisible())
        {
            ShellSub->HandleKeyReferenceRequested();
        }
    }
    if (UMurimWorldSubsystem* WorldSub = Ctx.GetWorldSubsystem())
    {
        WorldSub->DevSetClockRate(1);
    }
    if (AMurimPlayerController* PC = Ctx.GetPlayerController())
    {
        PC->FlushInputsForFocusLoss();
    }
    CenterSimulatedCursor(Ctx);
}

inline bool SetCleanCameraAndWorld(FMurimPlaytestContext& Ctx, const FMurimCameraPoseSpec& Pose, int32 TickOfDay,
                                   Murim::ESeason Season, Murim::EWeather Weather, int32 WetPpm, int32 SnowPpm,
                                   int64 Year = 1, int32 Day = 1, bool bPauseClock = true,
                                   bool bImmediateWeather = true)
{
    const FMurimDeterministicWorldSpec WorldSpec{Year, Season, Day, TickOfDay, Weather, WetPpm, SnowPpm, bPauseClock,
                                                 bImmediateWeather};
    const bool bOk = Ctx.SetDeterministicCameraAndWorld(Pose, WorldSpec);
    if (AMurimPlayerController* PC = Ctx.GetPlayerController())
    {
        PC->FlushInputsForFocusLoss();
    }
    CenterSimulatedCursor(Ctx);
    return bOk;
}

inline void TapKey(FMurimPlaytestContext& Ctx, const FKey& Key)
{
    Ctx.InjectKeyInput(Key, true);
    Ctx.InjectKeyInput(Key, false);
}

inline double AngleDiffDeg(double A, double B)
{
    double D = FMath::Fmod(A - B + 540.0, 360.0) - 180.0;
    return FMath::Abs(D);
}

inline double VectorAngleDeg(const FVector& A, const FVector& B)
{
    const FVector Na = A.GetSafeNormal();
    const FVector Nb = B.GetSafeNormal();
    if (Na.IsNearlyZero() || Nb.IsNearlyZero())
    {
        return 180.0;
    }
    const double Dot = FMath::Clamp(FVector::DotProduct(Na, Nb), -1.0, 1.0);
    return FMath::RadiansToDegrees(FMath::Acos(Dot));
}

inline double Vector2DAngleDeg(const FVector2D& A, const FVector2D& B)
{
    const FVector2D Na = A.GetSafeNormal();
    const FVector2D Nb = B.GetSafeNormal();
    if (Na.IsNearlyZero() || Nb.IsNearlyZero())
    {
        return 180.0;
    }
    const double Dot = FMath::Clamp(FVector2D::DotProduct(Na, Nb), -1.0, 1.0);
    return FMath::RadiansToDegrees(FMath::Acos(Dot));
}

inline bool CheckPaperToneCorners(const TArray<FColor>& Pixels, int32 Width = 1920, int32 Height = 1080)
{
    if (Pixels.Num() < Width * Height)
    {
        return false;
    }
    const FIntPoint Corners[4] = {
        FIntPoint(16, 16),
        FIntPoint(Width - 17, 16),
        FIntPoint(16, Height - 17),
        FIntPoint(Width - 17, Height - 17),
    };
    for (const FIntPoint& Pt : Corners)
    {
        const FColor& C = Pixels[Pt.Y * Width + Pt.X];
        if (FMath::Abs(int32(C.R) - 244) > 8 || FMath::Abs(int32(C.G) - 237) > 8 ||
            FMath::Abs(int32(C.B) - 219) > 8)
        {
            return false;
        }
    }
    return true;
}

inline bool CheckCapturePixelsNonUniformAndNoSkyWarning(const TArray<FColor>& Pixels, bool bCheckWarningMagenta = true)
{
    if (Pixels.Num() < 64)
    {
        return false;
    }
    uint8 MinR = 255, MaxR = 0, MinG = 255, MaxG = 0, MinB = 255, MaxB = 0;
    int32 MagentaPixels = 0;
    int64 NonBlack = 0;
    const int32 Step = FMath::Max(1, Pixels.Num() / 32768);
    for (int32 i = 0; i < Pixels.Num(); i += Step)
    {
        const FColor& Px = Pixels[i];
        MinR = FMath::Min(MinR, Px.R);
        MaxR = FMath::Max(MaxR, Px.R);
        MinG = FMath::Min(MinG, Px.G);
        MaxG = FMath::Max(MaxG, Px.G);
        MinB = FMath::Min(MinB, Px.B);
        MaxB = FMath::Max(MaxB, Px.B);
        if (Px.R > 2 || Px.G > 2 || Px.B > 2)
        {
            ++NonBlack;
        }
        if (bCheckWarningMagenta && Px.R > 220 && Px.G < 40 && Px.B > 220)
        {
            ++MagentaPixels;
        }
    }
    const bool bHasContrast = (int32(MaxR - MinR) + int32(MaxG - MinG) + int32(MaxB - MinB)) > 15;
    return NonBlack > 10 && bHasContrast && MagentaPixels == 0;
}

inline int32 CountNiagaraActiveParticles(const UNiagaraComponent* Comp)
{
    if (!Comp)
    {
        return 0;
    }
    int32 Total = 0;
    if (const FNiagaraSystemInstanceControllerConstPtr Controller = Comp->GetSystemInstanceController())
    {
        if (const FNiagaraSystemInstance* SysInst = Controller->GetSystemInstance_Unsafe())
        {
            for (const FNiagaraEmitterInstanceRef& EmitterInst : SysInst->GetEmitters())
            {
                Total += EmitterInst->GetNumParticles();
            }
        }
    }
    return Total;
}

inline bool ReadNiagaraUserFloat(const UNiagaraComponent* Comp, FName ParamName, float& OutVal)
{
    if (!Comp)
    {
        return false;
    }
    const FNiagaraParameterStore& Params = Comp->GetOverrideParameters();
    const FNiagaraVariableBase Var(FNiagaraTypeDefinition::GetFloatDef(), ParamName);
    if (Params.IndexOf(Var) == INDEX_NONE)
    {
        return false;
    }
    Params.GetParameterValue(OutVal, Var);
    return true;
}

inline bool CaptureSmallSceneDepthAndNormal(UWorld* World, const FVector& CamPos, const FRotator& CamRot,
                                            int32 ImgSize, float FovDeg, TArray<FLinearColor>& OutDepth,
                                            TArray<FLinearColor>& OutNormal, TArray<FColor>* OutFinalLdr = nullptr)
{
    if (!World)
    {
        return false;
    }
    auto MakeRT = [&](ETextureRenderTargetFormat Fmt) -> UTextureRenderTarget2D*
    {
        UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
        RT->RenderTargetFormat = Fmt;
        RT->bAutoGenerateMips = false;
        RT->InitCustomFormat(ImgSize, ImgSize, GetPixelFormatFromRenderTargetFormat(Fmt), Fmt == RTF_RGBA8);
        RT->UpdateResourceImmediate(true);
        return RT;
    };

    UTextureRenderTarget2D* DepthRT = MakeRT(RTF_RGBA32f);
    UTextureRenderTarget2D* NormRT = MakeRT(RTF_RGBA16f);
    UTextureRenderTarget2D* FinalRT = OutFinalLdr ? MakeRT(RTF_RGBA8) : nullptr;

    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    ASceneCapture2D* Cap = World->SpawnActor<ASceneCapture2D>(CamPos, CamRot, Spawn);
    if (!Cap || !Cap->GetCaptureComponent2D())
    {
        return false;
    }

    USceneCaptureComponent2D* Comp = Cap->GetCaptureComponent2D();
    Comp->FOVAngle = FovDeg;
    Comp->bCaptureEveryFrame = false;
    Comp->bCaptureOnMovement = false;
    Comp->bAlwaysPersistRenderingState = true;

    Comp->CaptureSource = ESceneCaptureSource::SCS_SceneDepth;
    Comp->TextureTarget = DepthRT;
    Comp->CaptureScene();
    FlushRenderingCommands();
    const bool bDepthOk = DepthRT->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(OutDepth);

    Comp->CaptureSource = ESceneCaptureSource::SCS_Normal;
    Comp->TextureTarget = NormRT;
    Comp->CaptureScene();
    FlushRenderingCommands();
    const bool bNormOk = NormRT->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(OutNormal);

    bool bLdrOk = true;
    if (OutFinalLdr && FinalRT)
    {
        Comp->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
        Comp->TextureTarget = FinalRT;
        Comp->CaptureScene();
        FlushRenderingCommands();
        bLdrOk = FinalRT->GameThread_GetRenderTargetResource()->ReadPixels(*OutFinalLdr);
    }

    Cap->Destroy();
    return bDepthOk && bNormOk && bLdrOk;
}

inline bool CaptureTinyLdrMeanLuminance(UWorld* World, const FVector& CamPos, const FRotator& CamRot, float FovDeg,
                                        double& OutMeanLuma)
{
    if (!World)
    {
        return false;
    }
    UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
    RT->RenderTargetFormat = RTF_RGBA8;
    RT->bAutoGenerateMips = false;
    RT->InitCustomFormat(16, 16, PF_B8G8R8A8, true);
    RT->UpdateResourceImmediate(true);

    FActorSpawnParameters Spawn;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    ASceneCapture2D* Cap = World->SpawnActor<ASceneCapture2D>(CamPos, CamRot, Spawn);
    if (!Cap || !Cap->GetCaptureComponent2D())
    {
        return false;
    }
    USceneCaptureComponent2D* Comp = Cap->GetCaptureComponent2D();
    Comp->FOVAngle = FovDeg;
    Comp->bCaptureEveryFrame = false;
    Comp->bCaptureOnMovement = false;
    Comp->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
    Comp->TextureTarget = RT;
    Comp->CaptureScene();
    FlushRenderingCommands();

    TArray<FColor> Pixels;
    const bool bOk = RT->GameThread_GetRenderTargetResource()->ReadPixels(Pixels);
    Cap->Destroy();
    if (!bOk || Pixels.Num() == 0)
    {
        return false;
    }
    double Sum = 0.0;
    for (const FColor& Px : Pixels)
    {
        Sum += (0.2126 * Px.R + 0.7152 * Px.G + 0.0722 * Px.B) / 255.0;
    }
    OutMeanLuma = Sum / static_cast<double>(Pixels.Num());
    return true;
}

inline bool FindDenseTreeClusterForSightFade(UWorld* World, FVector2D& OutTreeXY, FVector2D& OutFocusXY)
{
    if (!World)
    {
        return false;
    }
    TArray<FVector> TreeLocations;
    for (TActorIterator<AActor> It(World); It; ++It)
    {
        AActor* Actor = *It;
        if (!Actor)
        {
            continue;
        }
        TArray<UInstancedStaticMeshComponent*> ISMCs;
        Actor->GetComponents<UInstancedStaticMeshComponent>(ISMCs);
        for (UInstancedStaticMeshComponent* ISMC : ISMCs)
        {
            if (!ISMC || !ISMC->GetStaticMesh())
            {
                continue;
            }
            const FString MeshName = ISMC->GetStaticMesh()->GetName();
            if (!MeshName.Contains(TEXT("Tree")))
            {
                continue;
            }
            const int32 Count = ISMC->GetInstanceCount();
            for (int32 i = 0; i < Count; ++i)
            {
                FTransform Tf;
                if (ISMC->GetInstanceTransform(i, Tf, true))
                {
                    const FVector Pos = Tf.GetLocation();
                    const double F = FMath::Pow(FMath::Abs(Pos.X) / 80000.0, 4.0) +
                                     FMath::Pow(FMath::Abs(Pos.Y) / 60000.0, 4.0);
                    if (F < 0.75 && Pos.Z < 2200.0)
                    {
                        TreeLocations.Add(Pos);
                    }
                }
            }
        }
    }

    if (TreeLocations.Num() == 0)
    {
        return false;
    }

    // Pick a tree inside the valley floor that has >= 2 neighbors within 1500 cm and a valid ground hit 2500 cm north.
    FCollisionQueryParams Params(SCENE_QUERY_STAT(PT07_SightFadeSearch), false);
    for (int32 i = 0; i < TreeLocations.Num(); i += FMath::Max(1, TreeLocations.Num() / 400))
    {
        const FVector& Candidate = TreeLocations[i];
        int32 Neighbors = 0;
        for (int32 j = 0; j < TreeLocations.Num(); j += 4)
        {
            if (FVector2D::Distance(FVector2D(Candidate.X, Candidate.Y),
                                    FVector2D(TreeLocations[j].X, TreeLocations[j].Y)) < 1500.0)
            {
                ++Neighbors;
            }
        }
        if (Neighbors < 2)
        {
            continue;
        }
        const FVector2D FocusCandidate(Candidate.X + 2500.0, Candidate.Y);
        FHitResult Hit;
        if (World->LineTraceSingleByChannel(Hit, FVector(FocusCandidate.X, FocusCandidate.Y, 100000.0),
                                            FVector(FocusCandidate.X, FocusCandidate.Y, -30000.0), ECC_MurimGround,
                                            Params))
        {
            if (FMath::Abs(Hit.ImpactPoint.Z - Candidate.Z) < 600.0)
            {
                OutTreeXY = FVector2D(Candidate.X, Candidate.Y);
                OutFocusXY = FocusCandidate;
                return true;
            }
        }
    }

    const FVector& Fallback = TreeLocations[0];
    OutTreeXY = FVector2D(Fallback.X, Fallback.Y);
    OutFocusXY = OutTreeXY + FVector2D(2500.0, 0.0);
    return true;
}

/**
 * Reusable step-based state machine for asynchronous multi-frame playtests.
 */
class FMurimStepPlaytestRunner : public IMurimPlaytestRunner
{
public:
    virtual void Start(FMurimPlaytestContext& Ctx) override
    {
        StepIndex = 0;
        StepElapsedS = 0.0;
        StepFrames = 0;
        bWaitingCapture = false;
        OnStart(Ctx);
    }

    virtual EMurimPlaytestStatus Tick(FMurimPlaytestContext& Ctx, float DeltaTime) override
    {
        StepElapsedS += static_cast<double>(FMath::Max(0.0f, DeltaTime));
        ++StepFrames;

        if (bWaitingCapture)
        {
            if (Ctx.IsCapturePending())
            {
                return EMurimPlaytestStatus::Running;
            }
            bWaitingCapture = false;
            Ctx.ExpectTrue(Ctx.DidLastCaptureSucceed(),
                           FString::Printf(TEXT("Capture succeeded: %s"), *PendingCaptureLabel));
            if (OnCaptureCompleted(Ctx, PendingCaptureLabel))
            {
                AdvanceStep();
            }
            else
            {
                return EMurimPlaytestStatus::Failed;
            }
            return EMurimPlaytestStatus::Running;
        }

        const EMurimPlaytestStatus Result = OnTickStep(Ctx, DeltaTime);
        if (Result != EMurimPlaytestStatus::Running)
        {
            ResetCleanPlayingState(Ctx);
        }
        return Result;
    }

protected:
    virtual void OnStart(FMurimPlaytestContext& Ctx)
    {
        (void)Ctx;
    }
    virtual EMurimPlaytestStatus OnTickStep(FMurimPlaytestContext& Ctx, float DeltaTime) = 0;
    virtual bool OnCaptureCompleted(FMurimPlaytestContext& Ctx, const FString& CaptureName)
    {
        (void)Ctx;
        (void)CaptureName;
        return true;
    }

    void AdvanceStep(int32 NextStep = -1)
    {
        StepIndex = (NextStep >= 0) ? NextStep : (StepIndex + 1);
        StepElapsedS = 0.0;
        StepFrames = 0;
    }

    bool BeginCapture(FMurimPlaytestContext& Ctx, const FString& CaptureName)
    {
        PendingCaptureLabel = CaptureName;
        bWaitingCapture = Ctx.RequestCapture(CaptureName);
        if (!bWaitingCapture)
        {
            Ctx.AddError(FString::Printf(TEXT("Failed to start capture: %s"), *CaptureName));
            return false;
        }
        return true;
    }

    int32 StepIndex = 0;
    double StepElapsedS = 0.0;
    int32 StepFrames = 0;
    bool bWaitingCapture = false;
    FString PendingCaptureLabel;
};
} // namespace MurimPlaytest

#endif // !UE_BUILD_SHIPPING
