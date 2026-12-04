#include "Camera/MurimCameraPawn.h"
#include "Camera/MurimCameraRig.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/Engine.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/WorldSettings.h"
#include "Landscape.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Math/RandomStream.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#include "Misc/ScopeExit.h"
#include "MurimCollisionChannels.h"
#include "Player/MurimPlayerController.h"
#include "World/MurimWorldConfigs.h"
#include "World/MurimWorldSubsystem.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
constexpr EAutomationTestFlags CameraTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter;
constexpr double FixedStepS = 1.0 / 60.0;

void StepRigFrames(FMurimCameraRig& Rig, const FMurimCameraRigInput& Input, int32 NumFrames, double Dt = FixedStepS)
{
    for (int32 i = 0; i < NumFrames; ++i)
    {
        Rig.Step(Dt, Input);
    }
}

bool CheckPanCase(FAutomationTestBase& Test, const FString& Label, double YawDeg, const FMurimCameraRigInput& Input,
                  const FVector2D& ExpectedDir, double ExpectedSpeed)
{
    FMurimCameraRig Rig;
    Rig.SetPose(FVector2D(-35000.0, 0.0), YawDeg, Rig.GetConfig().ArmHomeCm, 0.0);
    if (ExpectedDir.X < 0.0 || ExpectedDir.Y < 0.0)
    {
        Rig.SetPose(FVector2D(0.0, 0.0), YawDeg, Rig.GetConfig().ArmHomeCm, 0.0);
    }

    StepRigFrames(Rig, Input, 120);
    const FVector2D Vel = Rig.GetPanVelocity();
    const double Speed = Vel.Size();

    if (ExpectedSpeed <= 0.0)
    {
        return Test.TestTrue(Label + TEXT(" zero speed"), Speed < 1e-3);
    }

    const FVector2D ActualDir = Vel / FMath::Max(Speed, 1e-9);
    const bool bSpeedOk = Test.TestTrue(Label + TEXT(" steady speed"), FMath::IsNearlyEqual(Speed, ExpectedSpeed, 1.0));
    const bool bDirOk = Test.TestTrue(Label + TEXT(" direction"), ActualDir.Equals(ExpectedDir, 1e-4));
    return bSpeedOk && bDirOk;
}

AActor* SpawnCollisionBox(UWorld* World, const FVector& Center, const FVector& HalfExtent, const FRotator& Rotation,
                          bool bBlockGround, bool bBlockFloor)
{
    FActorSpawnParameters SpawnParams;
    SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    AActor* Actor = World->SpawnActor<AActor>(AActor::StaticClass(), Center, Rotation, SpawnParams);
    if (!Actor)
    {
        return nullptr;
    }

    UBoxComponent* Box = NewObject<UBoxComponent>(Actor, TEXT("Box"));
    Box->SetBoxExtent(HalfExtent, false);
    Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Box->SetCollisionResponseToAllChannels(ECR_Ignore);
    Box->SetCollisionResponseToChannel(ECC_MurimGround, bBlockGround ? ECR_Block : ECR_Ignore);
    Box->SetCollisionResponseToChannel(ECC_MurimCameraFloor, bBlockFloor ? ECR_Block : ECR_Ignore);
    Box->SetWorldLocationAndRotation(Center, Rotation);
    Actor->SetRootComponent(Box);
    Box->RegisterComponent();
    return Actor;
}

void BuildCameraFloorTestGeometry(UWorld* World)
{
    // 1. Flat ground [-50000, 0], top at Z = 0.
    SpawnCollisionBox(World, FVector(-25000.0, 0.0, -100.0), FVector(25000.0, 10000.0, 100.0), FRotator::ZeroRotator,
                      true, true);

    // 2. 45-degree slope rising from (0, 0, 0) to (6000, 0, 6000).
    constexpr double SlopeHalfLen = 3000.0 * 1.4142135623730951;
    constexpr double SlopeHalfThick = 100.0;
    const FVector SlopeCenter(3000.0 + SlopeHalfThick * 0.7071067811865475, 0.0,
                              3000.0 - SlopeHalfThick * 0.7071067811865475);
    SpawnCollisionBox(World, SlopeCenter, FVector(SlopeHalfLen, 10000.0, SlopeHalfThick), FRotator(45.0, 0.0, 0.0),
                      true, true);

    // 3. 60 m plateau [6000, 12000], top at Z = 6000, vertical cliff face at X = 12000.
    SpawnCollisionBox(World, FVector(9000.0, 0.0, 3000.0), FVector(3000.0, 10000.0, 3000.0), FRotator::ZeroRotator,
                      true, true);

    // 4. Flat ground beyond cliff [12000, 50000], top at Z = 0.
    SpawnCollisionBox(World, FVector(31000.0, 0.0, -100.0), FVector(19000.0, 10000.0, 100.0), FRotator::ZeroRotator,
                      true, true);

    // 5. Tall rock collision block [20000, 22000] blocking ECC_MurimCameraFloor only (top at Z = 4000).
    SpawnCollisionBox(World, FVector(21000.0, 0.0, 2000.0), FVector(1000.0, 1500.0, 2000.0), FRotator::ZeroRotator,
                      false, true);
}

bool VerifyFloorFlightLeg(FAutomationTestBase& Test, UWorld* World, AMurimCameraPawn* Pawn,
                          UMaterialParameterCollectionInstance* MpcInst, const FVector2D& KeyDir, int32 NumSteps,
                          const FString& LegLabel)
{
    FMurimCameraRigInput Input;
    Input.KeyDir = KeyDir;
    Input.bFastPanHeld = true;
    Pawn->SetContinuousInput(Input);

    for (int32 Step = 0; Step < NumSteps; ++Step)
    {
        Pawn->Tick(static_cast<float>(FixedStepS));
        const FVector CamPos = Pawn->GetActorLocation();
        const FVector FocusPoint = Pawn->GetRig().GetFocusPoint();

        if (!Test.TestTrue(LegLabel + TEXT(" CameraZ >= FloorZ"), CamPos.Z >= Pawn->GetLastFloorZ() - 0.01))
        {
            return false;
        }

        FHitResult BelowHit;
        FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(CameraFloorVerifyBelow), false, Pawn);
        const FVector BelowStart(CamPos.X, CamPos.Y, 100000.0);
        const FVector BelowEnd(CamPos.X, CamPos.Y, -30000.0);
        if (World->LineTraceSingleByChannel(BelowHit, BelowStart, BelowEnd, ECC_MurimGround, TraceParams))
        {
            if (!Test.TestTrue(LegLabel + TEXT(" CameraZ >= 2600 above ground below"),
                               CamPos.Z >= static_cast<double>(BelowHit.ImpactPoint.Z) + 2600.0 - 0.1))
            {
                return false;
            }
        }

        const FCollisionShape Probe = FCollisionShape::MakeSphere(1.0f);
        if (!Test.TestFalse(LegLabel + TEXT(" outside CameraFloor collision"),
                            World->OverlapAnyTestByChannel(CamPos, FQuat::Identity, ECC_MurimCameraFloor, Probe)) ||
            !Test.TestFalse(LegLabel + TEXT(" outside Ground collision"),
                            World->OverlapAnyTestByChannel(CamPos, FQuat::Identity, ECC_MurimGround, Probe)))
        {
            return false;
        }

        if (!Test.TestTrue(LegLabel + TEXT(" SightStart equals camera"), CamPos.Equals(Pawn->GetSightStart(), 0.01)) ||
            !Test.TestTrue(LegLabel + TEXT(" SightEnd equals focus"), FocusPoint.Equals(Pawn->GetSightEnd(), 0.01)))
        {
            return false;
        }

        if (MpcInst)
        {
            FLinearColor MpcStart;
            FLinearColor MpcEnd;
            MpcInst->GetVectorParameterValue(FName(TEXT("SightStart")), MpcStart);
            MpcInst->GetVectorParameterValue(FName(TEXT("SightEnd")), MpcEnd);
            if (!Test.TestTrue(LegLabel + TEXT(" MPC SightStart"), FVector(MpcStart).Equals(CamPos, 0.1)) ||
                !Test.TestTrue(LegLabel + TEXT(" MPC SightEnd"), FVector(MpcEnd).Equals(FocusPoint, 0.1)))
            {
                return false;
            }
        }
    }
    return true;
}
} // namespace

// T-ENG-03: Pan directions relative to yaw, steady speeds, diagonal normalization, Shift, edge pan, and release ease.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameCameraPanTest, "Murim.Game.Camera.T_ENG_03_Pan", CameraTestFlags)

bool FMurimGameCameraPanTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    const FMurimCameraConfig Defaults;
    const double BaseSpeed = Defaults.PanSpeedPerArm * Defaults.ArmHomeCm; // 0.45 * 30000 = 13500 cm/s

    // Yaw 0: Forward = (+1, 0) North, Right = (0, +1) East.
    FMurimCameraRigInput Input;
    Input.KeyDir = FVector2D(1.0, 0.0);
    CheckPanCase(*this, TEXT("T-ENG-03 Yaw0 W"), 0.0, Input, FVector2D(1.0, 0.0), BaseSpeed);

    Input.KeyDir = FVector2D(-1.0, 0.0);
    CheckPanCase(*this, TEXT("T-ENG-03 Yaw0 S"), 0.0, Input, FVector2D(-1.0, 0.0), BaseSpeed);

    Input.KeyDir = FVector2D(0.0, 1.0);
    CheckPanCase(*this, TEXT("T-ENG-03 Yaw0 D"), 0.0, Input, FVector2D(0.0, 1.0), BaseSpeed);

    Input.KeyDir = FVector2D(0.0, -1.0);
    CheckPanCase(*this, TEXT("T-ENG-03 Yaw0 A"), 0.0, Input, FVector2D(0.0, -1.0), BaseSpeed);

    // Yaw 90: Forward = (0, +1) East, Right = (-1, 0) South.
    Input.KeyDir = FVector2D(1.0, 0.0);
    CheckPanCase(*this, TEXT("T-ENG-03 Yaw90 W"), 90.0, Input, FVector2D(0.0, 1.0), BaseSpeed);

    Input.KeyDir = FVector2D(-1.0, 0.0);
    CheckPanCase(*this, TEXT("T-ENG-03 Yaw90 S"), 90.0, Input, FVector2D(0.0, -1.0), BaseSpeed);

    Input.KeyDir = FVector2D(0.0, 1.0);
    CheckPanCase(*this, TEXT("T-ENG-03 Yaw90 D"), 90.0, Input, FVector2D(-1.0, 0.0), BaseSpeed);

    Input.KeyDir = FVector2D(0.0, -1.0);
    CheckPanCase(*this, TEXT("T-ENG-03 Yaw90 A"), 90.0, Input, FVector2D(1.0, 0.0), BaseSpeed);

    // W+A diagonal normalization at Yaw 0: Forward - Right normalized.
    Input.KeyDir = FVector2D(1.0, -1.0);
    CheckPanCase(*this, TEXT("T-ENG-03 W+A diagonal"), 0.0, Input, FVector2D(1.0, -1.0).GetSafeNormal(), BaseSpeed);

    // W+S opposite keys cancel to zero.
    Input.KeyDir = FVector2D(0.0, 0.0);
    CheckPanCase(*this, TEXT("T-ENG-03 W+S cancel"), 0.0, Input, FVector2D::ZeroVector, 0.0);

    // W + top edge = 2x speed (using Closest arm so 2s pan stays well inside interior).
    {
        FMurimCameraRig Rig;
        Rig.SetPose(FVector2D(0.0, 0.0), 0.0, Defaults.ArmMinCm, 0.0);
        FMurimCameraRigInput KeyPlusEdge;
        KeyPlusEdge.KeyDir = FVector2D(1.0, 0.0);
        KeyPlusEdge.EdgeDir = FVector2D(1.0, 0.0);
        StepRigFrames(Rig, KeyPlusEdge, 120);
        TestTrue(
            TEXT("T-ENG-03 W + top-edge = 2x speed"),
            FMath::IsNearlyEqual(Rig.GetPanVelocity().Size(), 2.0 * Defaults.PanSpeedPerArm * Defaults.ArmMinCm, 0.5));
    }

    // Shift = 2.5x speed, and release drops below 1% within 0.6s without reversing.
    {
        FMurimCameraRig Rig;
        Rig.SetPose(FVector2D(-40000.0, 0.0), 0.0, Defaults.ArmHomeCm, 0.0);
        FMurimCameraRigInput ShiftInput;
        ShiftInput.KeyDir = FVector2D(1.0, 0.0);
        ShiftInput.bFastPanHeld = true;
        StepRigFrames(Rig, ShiftInput, 120);
        const double SteadyShiftSpeed = Defaults.PanFastMultiplier * BaseSpeed;
        TestTrue(TEXT("T-ENG-03 Shift 2.5x speed"),
                 FMath::IsNearlyEqual(Rig.GetPanVelocity().Size(), SteadyShiftSpeed, 1.0));

        const FVector2D InitialDir = Rig.GetPanVelocity().GetSafeNormal();
        const FMurimCameraRigInput ReleaseInput;
        for (int32 i = 0; i < 36; ++i)
        {
            Rig.Step(FixedStepS, ReleaseInput);
            TestTrue(TEXT("T-ENG-03 release never reverses"),
                     FVector2D::DotProduct(Rig.GetPanVelocity(), InitialDir) >= 0.0);
        }
        TestTrue(TEXT("T-ENG-03 release falls below 1% within 0.6s"),
                 Rig.GetPanVelocity().Size() < 0.01 * SteadyShiftSpeed);
    }

    // Verify edge-pan physical pixel detection helper.
    const FIntPoint ScreenSize(1920, 1080);
    TestEqual(TEXT("T-ENG-03 top-left corner edge pan"),
              AMurimPlayerController::ComputeEdgePanDirection(FVector2D(2.0, 2.0), ScreenSize, 6),
              FVector2D(1.0, -1.0));
    TestEqual(TEXT("T-ENG-03 bottom-right corner edge pan"),
              AMurimPlayerController::ComputeEdgePanDirection(FVector2D(1918.0, 1078.0), ScreenSize, 6),
              FVector2D(-1.0, 1.0));
    TestEqual(TEXT("T-ENG-03 center interior no edge pan"),
              AMurimPlayerController::ComputeEdgePanDirection(FVector2D(960.0, 540.0), ScreenSize, 6),
              FVector2D::ZeroVector);

    return true;
}

// T-ENG-04: Turn keys & orbit drag, yaw wrap, zoom limits, auto-pitch, tilt clamping & persistence.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameCameraTurnTiltZoomTest, "Murim.Game.Camera.T_ENG_04_TurnTiltZoom",
                                 CameraTestFlags)

bool FMurimGameCameraTurnTiltZoomTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    const FMurimCameraConfig Defaults;

    // Q, E, Q+E settle within 0.6s (tested across 1s).
    {
        FMurimCameraRig Rig;
        FMurimCameraRigInput TurnInput;
        TurnInput.TurnAxis = -1.0;
        StepRigFrames(Rig, TurnInput, 36); // 0.6 s
        TestTrue(TEXT("T-ENG-04 Q within 1% of -100 deg/s at 0.6s"),
                 FMath::IsNearlyEqual(Rig.GetYawVelocity(), -100.0, 1.0));
        StepRigFrames(Rig, TurnInput, 24); // 1.0 s total
        TestTrue(TEXT("T-ENG-04 Q settles at -100 deg/s"), FMath::IsNearlyEqual(Rig.GetYawVelocity(), -100.0, 0.05));

        TurnInput.TurnAxis = 1.0;
        Rig.Initialize(Defaults);
        StepRigFrames(Rig, TurnInput, 36);
        TestTrue(TEXT("T-ENG-04 E within 1% of +100 deg/s at 0.6s"),
                 FMath::IsNearlyEqual(Rig.GetYawVelocity(), 100.0, 1.0));
        StepRigFrames(Rig, TurnInput, 24);
        TestTrue(TEXT("T-ENG-04 E settles at +100 deg/s"), FMath::IsNearlyEqual(Rig.GetYawVelocity(), 100.0, 0.05));

        TurnInput.TurnAxis = 0.0;
        Rig.Initialize(Defaults);
        StepRigFrames(Rig, TurnInput, 60);
        TestEqual(TEXT("T-ENG-04 Q+E yaw velocity 0"), Rig.GetYawVelocity(), 0.0);
    }

    // 100 counts drag right/left = +-25 degrees exactly, and yaw wraps past 360 cleanly.
    {
        FMurimCameraRig Rig;
        FMurimCameraRigInput DragInput;
        DragInput.bOrbitHeld = true;
        DragInput.OrbitDeltaCounts = FVector2D(100.0, 0.0);
        Rig.Step(FixedStepS, DragInput);
        TestTrue(TEXT("T-ENG-04 100 counts right = +25 deg"), FMath::IsNearlyEqual(Rig.GetYawDeg(), 25.0, 1e-9));

        DragInput.OrbitDeltaCounts = FVector2D(-100.0, 0.0);
        Rig.Step(FixedStepS, DragInput);
        TestTrue(TEXT("T-ENG-04 100 counts left returns to 0 deg"), FMath::IsNearlyEqual(Rig.GetYawDeg(), 0.0, 1e-9));

        Rig.SetPose(Defaults.HomeFocusCm, 350.0, Defaults.ArmHomeCm, 0.0);
        DragInput.OrbitDeltaCounts = FVector2D(100.0, 0.0);
        Rig.Step(FixedStepS, DragInput);
        TestTrue(TEXT("T-ENG-04 yaw wraps past 360 to 15 deg"), FMath::IsNearlyEqual(Rig.GetYawDeg(), 15.0, 1e-9));

        DragInput.OrbitDeltaCounts = FVector2D(-100.0, 0.0);
        Rig.Step(FixedStepS, DragInput);
        TestTrue(TEXT("T-ENG-04 yaw wraps below 0 back to 350 deg"),
                 FMath::IsNearlyEqual(Rig.GetYawDeg(), 350.0, 1e-9));
    }

    // Wheel 30 notches each way: Arm reaches 4,000 and 235,000 and stays.
    {
        FMurimCameraRig Rig;
        FMurimCameraRigInput ZoomIn;
        ZoomIn.WheelNotches = 30.0;
        Rig.Step(FixedStepS, ZoomIn);
        StepRigFrames(Rig, FMurimCameraRigInput(), 120);
        TestTrue(TEXT("T-ENG-04 zoom in reaches 4000 cm"),
                 FMath::IsNearlyEqual(Rig.GetArmCm(), Defaults.ArmMinCm, 1e-3));
        Rig.Step(FixedStepS, ZoomIn);
        TestTrue(TEXT("T-ENG-04 extra forward wheel holds 4000 cm"),
                 FMath::IsNearlyEqual(Rig.GetArmTargetCm(), Defaults.ArmMinCm, 1e-9));

        FMurimCameraRigInput ZoomOut;
        ZoomOut.WheelNotches = -30.0;
        Rig.Step(FixedStepS, ZoomOut);
        StepRigFrames(Rig, FMurimCameraRigInput(), 120);
        TestTrue(TEXT("T-ENG-04 zoom out reaches 235000 cm"),
                 FMath::IsNearlyEqual(Rig.GetArmCm(), Defaults.ArmMaxCm, 1e-2));
        Rig.Step(FixedStepS, ZoomOut);
        TestTrue(TEXT("T-ENG-04 extra back wheel holds 235000 cm"),
                 FMath::IsNearlyEqual(Rig.GetArmTargetCm(), Defaults.ArmMaxCm, 1e-9));
    }

    // Auto pitch at Closest (45.0), Home (56.4), Farthest (68.0), EffectiveArm at Closest + 12 deg, top-of-frustum.
    {
        FMurimCameraRig Rig;
        Rig.SetPose(Defaults.HomeFocusCm, 0.0, Defaults.ArmMinCm, 0.0);
        TestTrue(TEXT("T-ENG-04 Closest auto pitch = 45.0"), FMath::IsNearlyEqual(Rig.GetAutoPitchDeg(), 45.0, 0.1));

        Rig.SetPose(Defaults.HomeFocusCm, 0.0, Defaults.ArmHomeCm, 0.0);
        TestTrue(TEXT("T-ENG-04 Home auto pitch = 56.4"), FMath::IsNearlyEqual(Rig.GetAutoPitchDeg(), 56.4, 0.1));

        Rig.SetPose(Defaults.HomeFocusCm, 0.0, Defaults.ArmMaxCm, 0.0);
        TestTrue(TEXT("T-ENG-04 Farthest auto pitch = 68.0"), FMath::IsNearlyEqual(Rig.GetAutoPitchDeg(), 68.0, 0.1));

        Rig.SetPose(Defaults.HomeFocusCm, 0.0, Defaults.ArmMinCm, 12.0 - 45.0);
        Rig.SetFocusZ(100.0);
        TestTrue(TEXT("T-ENG-04 Closest 12 deg EffectiveArmCm ~ 12505"),
                 FMath::IsNearlyEqual(Rig.GetEffectiveArmCm(), 12505.31, 1.0));
        TestTrue(TEXT("T-ENG-04 Closest 12 deg RigZ = FocusZ + 2600"),
                 FMath::IsNearlyEqual(Rig.GetRigCameraPosition().Z, 100.0 + 2600.0, 0.05));

        const double HalfVFov =
            FMurimCameraRig::ComputeVerticalFovDegFromHorizontal16x9(Defaults.HorizontalFovDeg) * 0.5;
        const double TopRayAboveHorizDeg = -(Rig.GetPitchDeg() - HalfVFov);
        TestTrue(TEXT("T-ENG-04 top-of-frustum ray +9.5 deg above horizontal"),
                 FMath::IsNearlyEqual(TopRayAboveHorizDeg, 9.5, 0.05));
    }

    // Over-drag by 500 counts at Closest, Home, Farthest, then back 10 counts changes pitch immediately.
    const double TestArms[] = {Defaults.ArmMinCm, Defaults.ArmHomeCm, Defaults.ArmMaxCm};
    for (double TestArm : TestArms)
    {
        FMurimCameraRig Rig;
        Rig.SetPose(Defaults.HomeFocusCm, 0.0, TestArm, 0.0);

        FMurimCameraRigInput DragDown;
        DragDown.bOrbitHeld = true;
        DragDown.OrbitDeltaCounts = FVector2D(0.0, -500.0);
        Rig.Step(FixedStepS, DragDown);
        TestTrue(TEXT("T-ENG-04 clamped at min pitch 12"), FMath::IsNearlyEqual(Rig.GetPitchDeg(), 12.0, 1e-6));

        FMurimCameraRigInput DragUpSmall;
        DragUpSmall.bOrbitHeld = true;
        DragUpSmall.OrbitDeltaCounts = FVector2D(0.0, 10.0);
        Rig.Step(FixedStepS, DragUpSmall);
        TestTrue(TEXT("T-ENG-04 10 counts up from min changes pitch at once to 14"),
                 FMath::IsNearlyEqual(Rig.GetPitchDeg(), 14.0, 1e-6));

        FMurimCameraRigInput DragUp;
        DragUp.bOrbitHeld = true;
        DragUp.OrbitDeltaCounts = FVector2D(0.0, 500.0);
        Rig.Step(FixedStepS, DragUp);
        TestTrue(TEXT("T-ENG-04 clamped at max pitch 80"), FMath::IsNearlyEqual(Rig.GetPitchDeg(), 80.0, 1e-6));

        FMurimCameraRigInput DragDownSmall;
        DragDownSmall.bOrbitHeld = true;
        DragDownSmall.OrbitDeltaCounts = FVector2D(0.0, -10.0);
        Rig.Step(FixedStepS, DragDownSmall);
        TestTrue(TEXT("T-ENG-04 10 counts down from max changes pitch at once to 78"),
                 FMath::IsNearlyEqual(Rig.GetPitchDeg(), 78.0, 1e-6));
    }

    // Tilt offset set at Home or Far stays unchanged after zooming to Closest and back.
    {
        FMurimCameraRig Rig;
        Rig.SetPose(Defaults.HomeFocusCm, 0.0, Defaults.ArmHomeCm, 10.0);
        FMurimCameraRigInput ZoomIn;
        ZoomIn.WheelNotches = 20.0;
        Rig.Step(FixedStepS, ZoomIn);
        StepRigFrames(Rig, FMurimCameraRigInput(), 120);
        TestTrue(TEXT("T-ENG-04 tilt offset preserved zooming to Closest"),
                 FMath::IsNearlyEqual(Rig.GetTiltOffsetDeg(), 10.0, 1e-9));
        TestTrue(TEXT("T-ENG-04 pitch always within [12, 80]"), Rig.GetPitchDeg() >= 12.0 && Rig.GetPitchDeg() <= 80.0);

        FMurimCameraRigInput ZoomOut;
        ZoomOut.WheelNotches = -20.0;
        Rig.Step(FixedStepS, ZoomOut);
        StepRigFrames(Rig, FMurimCameraRigInput(), 120);
        TestTrue(TEXT("T-ENG-04 tilt offset preserved zooming back"),
                 FMath::IsNearlyEqual(Rig.GetTiltOffsetDeg(), 10.0, 1e-9));
    }

    return true;
}

// T-ENG-05: 10,000 random steps at 60 Hz & 240 Hz stay inside f <= 1; monotonic ease at edges & gap.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameCameraBoundsTest, "Murim.Game.Camera.T_ENG_05_Bounds", CameraTestFlags)

bool FMurimGameCameraBoundsTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    const FMurimCameraConfig Defaults;
    FRandomStream Rng(12345);

    const double StepRates[] = {1.0 / 60.0, 1.0 / 240.0};
    for (double Dt : StepRates)
    {
        FMurimCameraRig Rig;
        Rig.SetPose(FVector2D(Rng.FRandRange(-70000.0f, 70000.0f), Rng.FRandRange(-50000.0f, 50000.0f)),
                    Rng.FRandRange(0.0f, 360.0f), Rng.FRandRange(4000.0f, 235000.0f), Rng.FRandRange(-20.0f, 20.0f));

        for (int32 Step = 0; Step < 10000; ++Step)
        {
            FMurimCameraRigInput Input;
            Input.KeyDir = FVector2D(Rng.RandRange(-1, 1), Rng.RandRange(-1, 1));
            Input.EdgeDir = FVector2D(Rng.RandRange(-1, 1), Rng.RandRange(-1, 1));
            Input.TurnAxis = static_cast<double>(Rng.RandRange(-1, 1));
            Input.bFastPanHeld = Rng.RandRange(0, 1) == 1;
            Input.bOrbitHeld = Rng.RandRange(0, 4) == 0;
            if (Input.bOrbitHeld)
            {
                Input.OrbitDeltaCounts = FVector2D(Rng.FRandRange(-40.0f, 40.0f), Rng.FRandRange(-40.0f, 40.0f));
            }
            if (Rng.RandRange(0, 15) == 0)
            {
                Input.WheelNotches = static_cast<double>(Rng.RandRange(-2, 2));
            }
            Rig.Step(Dt, Input);

            if (!TestTrue(TEXT("T-ENG-05 f <= 1 on every random step"), Rig.GetBoundsValue() <= 1.0 + 1e-4))
            {
                return false;
            }
        }
    }

    // Pan outward from origin at full Shift + key + edge speed toward each side and the gap.
    const double GapYawDeg = FMath::RadiansToDegrees(FMath::Atan2(35000.0, -77600.0));
    const double OutwardYaws[] = {0.0, 90.0, 180.0, 270.0, GapYawDeg};
    for (double Dt : StepRates)
    {
        const int32 MaxSteps = (Dt < 0.01) ? 4800 : 1200; // 20 seconds
        for (double YawDeg : OutwardYaws)
        {
            FMurimCameraRig Rig;
            Rig.SetPose(FVector2D::ZeroVector, YawDeg, Defaults.ArmHomeCm, 0.0);

            FMurimCameraRigInput FullOut;
            FullOut.KeyDir = FVector2D(1.0, 0.0);
            FullOut.EdgeDir = FVector2D(1.0, 0.0);
            FullOut.bFastPanHeld = true;

            bool bWasInEaseZone = false;
            double PrevOutSpeed = 0.0;
            for (int32 Step = 0; Step < MaxSteps; ++Step)
            {
                Rig.Step(Dt, FullOut);
                const double F = Rig.GetBoundsValue();
                if (!TestTrue(TEXT("T-ENG-05 outward pan f <= 1"), F <= 1.0 + 1e-4))
                {
                    return false;
                }

                if (F > Defaults.EdgeEaseStart)
                {
                    const FVector2D Grad = Rig.GetBoundsGradient(Rig.GetFocus());
                    const FVector2D OutUnit = Grad.GetSafeNormal();
                    const double OutSpeed = FVector2D::DotProduct(Rig.GetPanVelocity(), OutUnit);
                    if (bWasInEaseZone)
                    {
                        if (!TestTrue(TEXT("T-ENG-05 outward speed monotonically non-increasing for f > 0.75"),
                                      OutSpeed <= PrevOutSpeed + 1e-3))
                        {
                            return false;
                        }
                    }
                    bWasInEaseZone = true;
                    PrevOutSpeed = OutSpeed;
                }
            }

            const FVector2D FinalOutUnit = Rig.GetBoundsGradient(Rig.GetFocus()).GetSafeNormal();
            const double FinalOutSpeed = FVector2D::DotProduct(Rig.GetPanVelocity(), FinalOutUnit);
            TestTrue(TEXT("T-ENG-05 focus rests on bounds curve"), Rig.GetBoundsValue() >= 0.999);
            TestTrue(TEXT("T-ENG-05 outward speed settles to rest"), FinalOutSpeed < 1.0);
        }
    }

    return true;
}

// T-ENG-06: Home glide timing, exact rest state, and held-key / edge-pan latching (EC-7).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameCameraHomeTest, "Murim.Game.Camera.T_ENG_06_Home", CameraTestFlags)

bool FMurimGameCameraHomeTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    const FMurimCameraConfig Defaults;

    // Glide from random moving pose.
    {
        FMurimCameraRig Rig;
        Rig.SetPose(FVector2D(25000.0, -18000.0), 215.0, 95000.0, -12.0);
        FMurimCameraRigInput PanFirst;
        PanFirst.KeyDir = FVector2D(1.0, 1.0);
        PanFirst.TurnAxis = 1.0;
        StepRigFrames(Rig, PanFirst, 30);

        FMurimCameraRigInput HomeInput;
        HomeInput.bHomePressed = true;
        Rig.Step(FixedStepS, HomeInput);
        StepRigFrames(Rig, FMurimCameraRigInput(), 35); // 36 frames total = 0.6s

        TestFalse(TEXT("T-ENG-06 glide finished at 0.6s"), Rig.IsHomeGliding());
        TestTrue(TEXT("T-ENG-06 Focus == HomeFocusCm"), Rig.GetFocus().Equals(Defaults.HomeFocusCm, 1e-6));
        TestTrue(TEXT("T-ENG-06 YawDeg == 0"), FMath::IsNearlyEqual(Rig.GetYawDeg(), 0.0, 1e-6));
        TestTrue(TEXT("T-ENG-06 ArmCm == ArmHomeCm"), FMath::IsNearlyEqual(Rig.GetArmCm(), Defaults.ArmHomeCm, 1e-6));
        TestTrue(TEXT("T-ENG-06 TiltOffsetDeg == 0"), FMath::IsNearlyEqual(Rig.GetTiltOffsetDeg(), 0.0, 1e-6));
        TestEqual(TEXT("T-ENG-06 PanVelocity zero"), Rig.GetPanVelocity(), FVector2D::ZeroVector);
        TestEqual(TEXT("T-ENG-06 YawVelocity zero"), Rig.GetYawVelocity(), 0.0);
    }

    // Home while W is held and pointer is at edge: latched off for 2s until released and re-pressed.
    {
        FMurimCameraRig Rig;
        Rig.SetPose(FVector2D(10000.0, 15000.0), 310.0, 8000.0, 8.0);

        FMurimCameraRigInput HeldWithHome;
        HeldWithHome.KeyDir = FVector2D(1.0, 0.0);
        HeldWithHome.EdgeDir = FVector2D(1.0, 0.0);
        HeldWithHome.bHomePressed = true;
        Rig.Step(FixedStepS, HeldWithHome);

        FMurimCameraRigInput StillHeld;
        StillHeld.KeyDir = FVector2D(1.0, 0.0);
        StillHeld.EdgeDir = FVector2D(1.0, 0.0);
        StepRigFrames(Rig, StillHeld, 35); // 0.6s total

        TestTrue(TEXT("T-ENG-06 Home reached while W+edge held"), Rig.GetFocus().Equals(Defaults.HomeFocusCm, 1e-6));
        TestEqual(TEXT("T-ENG-06 velocities zero while W+edge held"), Rig.GetPanVelocity(), FVector2D::ZeroVector);

        StepRigFrames(Rig, StillHeld, 120); // Further 2s
        TestTrue(TEXT("T-ENG-06 stays at rest for 2s while W+edge held"),
                 Rig.GetFocus().Equals(Defaults.HomeFocusCm, 1e-6));
        TestEqual(TEXT("T-ENG-06 velocity stays zero for 2s"), Rig.GetPanVelocity(), FVector2D::ZeroVector);

        // Release W and edge, then press W again -> pans again.
        Rig.Step(FixedStepS, FMurimCameraRigInput());
        FMurimCameraRigInput RepressW;
        RepressW.KeyDir = FVector2D(1.0, 0.0);
        StepRigFrames(Rig, RepressW, 10);
        TestTrue(TEXT("T-ENG-06 pans again after releasing and pressing W"), Rig.GetPanVelocity().X > 100.0);
        TestTrue(TEXT("T-ENG-06 focus moves after repressing W"), Rig.GetFocus().X > Defaults.HomeFocusCm.X);
    }

    // CancelMotionForFocusLoss stops glide and velocities at current pose (§3.9.4).
    {
        FMurimCameraRig Rig;
        Rig.SetPose(FVector2D(10000.0, 10000.0), 90.0, 50000.0, 5.0);
        Rig.StartHomeGlide();
        StepRigFrames(Rig, FMurimCameraRigInput(), 10);
        const FVector2D MidFocus = Rig.GetFocus();
        const double MidArm = Rig.GetArmCm();
        Rig.CancelMotionForFocusLoss();
        TestFalse(TEXT("T-ENG-06 focus loss cancels Home glide"), Rig.IsHomeGliding());
        TestTrue(TEXT("T-ENG-06 focus loss preserves ArmTarget == Arm"),
                 FMath::IsNearlyEqual(Rig.GetArmTargetCm(), MidArm, 1e-6));
        StepRigFrames(Rig, FMurimCameraRigInput(), 30);
        TestTrue(TEXT("T-ENG-06 focus loss leaves rig at rest"), Rig.GetFocus().Equals(MidFocus, 1e-6));
    }

    return true;
}

// T-ENG-07: Camera floor sweep over flat ground, 45-degree slope, 60m cliff, and rock collision block.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameCameraFloorTest, "Murim.Game.Camera.T_ENG_07_CameraFloor", CameraTestFlags)

bool FMurimGameCameraFloorTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    if (!GEngine)
    {
        return false;
    }

    UWorld* TestWorld = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MurimCameraFloorTestWorld"));
    TestNotNull(TEXT("T-ENG-07 created isolated test world"), TestWorld);
    if (!TestWorld)
    {
        return false;
    }

    FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
    WorldContext.SetCurrentWorld(TestWorld);

    ON_SCOPE_EXIT
    {
        if (TestWorld && GEngine)
        {
            TestWorld->BeginTearingDown();
            GEngine->DestroyWorldContext(TestWorld);
            TestWorld->DestroyWorld(false);
        }
    };

    const FURL EmptyUrl;
    TestWorld->InitializeActorsForPlay(EmptyUrl);
    if (AWorldSettings* Settings = TestWorld->GetWorldSettings())
    {
        Settings->NotifyBeginPlay();
        Settings->NotifyMatchStarted();
    }
    TestWorld->BeginPlay();

    BuildCameraFloorTestGeometry(TestWorld);

    FActorSpawnParameters PawnParams;
    PawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    AMurimCameraPawn* Pawn = TestWorld->SpawnActor<AMurimCameraPawn>(
        AMurimCameraPawn::StaticClass(), FVector(-15000.0, 0.0, 0.0), FRotator::ZeroRotator, PawnParams);
    TestNotNull(TEXT("T-ENG-07 spawned AMurimCameraPawn"), Pawn);
    if (!Pawn)
    {
        return false;
    }

    const FMurimCameraConfig Defaults;
    // Check flat-ground RigZ at 45 degrees auto-pitch (+2828 cm) and 12 degrees (+2600 cm).
    Pawn->GetRig().SetPose(FVector2D(-15000.0, 0.0), 0.0, Defaults.ArmMinCm, 0.0);
    Pawn->InitializeFocusZFromGround();
    TestTrue(TEXT("T-ENG-07 flat ground FocusZ == 0"), FMath::IsNearlyEqual(Pawn->GetRig().GetFocusZ(), 0.0, 0.1));
    TestTrue(TEXT("T-ENG-07 flat ground 45 deg CameraZ = FocusZ + 2828"),
             FMath::IsNearlyEqual(Pawn->GetCurrentCameraZ(), 2828.427, 1.0));

    Pawn->GetRig().SetPose(FVector2D(-15000.0, 0.0), 0.0, Defaults.ArmMinCm, 12.0 - 45.0);
    Pawn->InitializeFocusZFromGround();
    TestTrue(TEXT("T-ENG-07 flat ground 12 deg CameraZ = FocusZ + 2600"),
             FMath::IsNearlyEqual(Pawn->GetCurrentCameraZ(), 2600.0, 0.1));

    if (TestTrue(TEXT("T-ENG-07 /Game/Maps/Tests/CameraFloorTest exists"),
                 FPackageName::DoesPackageExist(TEXT("/Game/Maps/Tests/CameraFloorTest"))))
    {
        UPackage* FloorMapPkg = LoadPackage(nullptr, TEXT("/Game/Maps/Tests/CameraFloorTest"), LOAD_None);
        TestNotNull(TEXT("T-ENG-07 CameraFloorTest package loaded"), FloorMapPkg);
        UWorld* FloorMapWorld = FloorMapPkg ? UWorld::FindWorldInPackage(FloorMapPkg) : nullptr;
        TestNotNull(TEXT("T-ENG-07 CameraFloorTest world loaded cleanly"), FloorMapWorld);
    }

    UMaterialParameterCollectionInstance* MpcInst = nullptr;
    if (TestTrue(TEXT("T-ENG-07 /Game/World/MPC_World exists"),
                 FPackageName::DoesPackageExist(TEXT("/Game/World/MPC_World"))))
    {
        UMaterialParameterCollection* Mpc =
            LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/World/MPC_World.MPC_World"));
        TestNotNull(TEXT("T-ENG-07 MPC_World loaded"), Mpc);
        if (Mpc)
        {
            MpcInst = TestWorld->GetParameterCollectionInstance(Mpc);
            TestNotNull(TEXT("T-ENG-07 MPC_World instance valid"), MpcInst);
        }
    }

    // Fly forward (+X from -15000 across slope, cliff, and rock block to ~+36000) and back (-X).
    const bool bForwardOk =
        VerifyFloorFlightLeg(*this, TestWorld, Pawn, MpcInst, FVector2D(1.0, 0.0), 720, TEXT("T-ENG-07 forward"));
    const bool bBackwardOk =
        VerifyFloorFlightLeg(*this, TestWorld, Pawn, MpcInst, FVector2D(-1.0, 0.0), 720, TEXT("T-ENG-07 backward"));

    return bForwardOk && bBackwardOk;
}

namespace
{
bool VerifySingleCameraStepInvariants(FAutomationTestBase& Test, UWorld* World, AMurimCameraPawn* Pawn,
                                      UMaterialParameterCollectionInstance* MpcInst, const FString& StepLabel)
{
    const FVector CamPos(Pawn->GetActorLocation().X, Pawn->GetActorLocation().Y, Pawn->GetCurrentCameraZ());
    if (!Test.TestTrue(StepLabel + TEXT(" CameraZ >= FloorZ"), CamPos.Z >= Pawn->GetLastFloorZ() - 0.01))
    {
        return false;
    }

    FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(MurimCameraInvariant), false, Pawn);
    FHitResult BelowHit;
    const FVector BelowStart(CamPos.X, CamPos.Y, CamPos.Z - 1.0);
    const FVector BelowEnd(CamPos.X, CamPos.Y, -100000.0);
    if (World->LineTraceSingleByChannel(BelowHit, BelowStart, BelowEnd, ECC_MurimGround, TraceParams))
    {
        if (!Test.TestTrue(StepLabel + TEXT(" CameraZ >= GroundZ + 2600"),
                           CamPos.Z >= static_cast<double>(BelowHit.ImpactPoint.Z) + 2600.0 - 0.1))
        {
            return false;
        }
    }

    const FCollisionShape Probe = FCollisionShape::MakeSphere(25.0f);
    if (!Test.TestFalse(StepLabel + TEXT(" outside ECC_MurimCameraFloor"),
                        World->OverlapAnyTestByChannel(CamPos, FQuat::Identity, ECC_MurimCameraFloor, Probe)) ||
        !Test.TestFalse(StepLabel + TEXT(" outside ECC_MurimGround"),
                        World->OverlapAnyTestByChannel(CamPos, FQuat::Identity, ECC_MurimGround, Probe)))
    {
        return false;
    }

    FLinearColor SightStart = FLinearColor::Black;
    FLinearColor SightEnd = FLinearColor::Black;
    MpcInst->GetVectorParameterValue(TEXT("SightStart"), SightStart);
    MpcInst->GetVectorParameterValue(TEXT("SightEnd"), SightEnd);
    const bool bSightFinite = FMath::IsFinite(SightStart.R) && FMath::IsFinite(SightStart.G) &&
                              FMath::IsFinite(SightStart.B) && FMath::IsFinite(SightEnd.R) &&
                              FMath::IsFinite(SightEnd.G) && FMath::IsFinite(SightEnd.B);
    const double SightLen = FVector(SightEnd.R - SightStart.R, SightEnd.G - SightStart.G, SightEnd.B - SightStart.B).Size();
    if (!Test.TestTrue(StepLabel + TEXT(" valid SightStart/SightEnd"), bSightFinite && SightLen > 10.0))
    {
        return false;
    }

    return true;
}

bool CreateStreamedCameraTestWorld(FAutomationTestBase& Test, const TCHAR* MapPath, const TCHAR* WorldName,
                                   UWorld*& OutWorld, AMurimCameraPawn*& OutPawn,
                                   UMaterialParameterCollectionInstance*& OutMpcInst)
{
    UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, FName(WorldName));
    Test.TestNotNull(FString::Printf(TEXT("T-ENG-18 created %s test world"), WorldName), World);
    if (!World || !GEngine)
    {
        return false;
    }

    FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
    WorldContext.SetCurrentWorld(World);
    OutWorld = World;

    World->InitializeActorsForPlay(FURL());
    if (AWorldSettings* WS = World->GetWorldSettings())
    {
        WS->NotifyBeginPlay();
        WS->NotifyMatchStarted();
    }
    World->BeginPlay();

    bool bStreamOk = false;
    ULevelStreamingDynamic* Streaming =
        ULevelStreamingDynamic::LoadLevelInstance(World, MapPath, FVector::ZeroVector, FRotator::ZeroRotator, bStreamOk);
    Test.TestTrue(FString::Printf(TEXT("T-ENG-18 LoadLevelInstance %s succeeded"), MapPath), bStreamOk);
    World->UpdateLevelStreaming();
    World->FlushLevelStreaming(EFlushLevelStreamingType::Full);
    if (!bStreamOk || !Streaming || !Streaming->GetLoadedLevel())
    {
        return false;
    }

    int32 ActorCount = Streaming->GetLoadedLevel()->Actors.Num();
    Test.AddInfo(FString::Printf(TEXT("T-ENG-18 %s streamed %d actors, Loaded=%d, Visible=%d"), MapPath, ActorCount,
                                 Streaming->IsLevelLoaded() ? 1 : 0, Streaming->IsLevelVisible() ? 1 : 0));

    FActorSpawnParameters SpawnParams;
    SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    APlayerController* PC = World->SpawnActor<APlayerController>(SpawnParams);
    AMurimCameraPawn* Pawn = World->SpawnActor<AMurimCameraPawn>(SpawnParams);
    Test.TestNotNull(TEXT("T-ENG-18 spawned APlayerController"), PC);
    Test.TestNotNull(TEXT("T-ENG-18 spawned AMurimCameraPawn"), Pawn);
    if (!PC || !Pawn)
    {
        return false;
    }
    PC->Possess(Pawn);

    FMurimCameraConfig CamCfg;
    if (const UMurimWorldSubsystem* WorldSub = World->GetSubsystem<UMurimWorldSubsystem>())
    {
        CamCfg = WorldSub->GetCameraConfig();
    }
    Pawn->InitializeRigConfig(CamCfg);
    OutPawn = Pawn;

    UMaterialParameterCollection* Mpc =
        LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/World/MPC_World.MPC_World"));
    Test.TestNotNull(TEXT("T-ENG-18 loaded /Game/World/MPC_World"), Mpc);
    OutMpcInst = Mpc ? World->GetParameterCollectionInstance(Mpc) : nullptr;
    Test.TestNotNull(TEXT("T-ENG-18 resolved MPC_World instance"), OutMpcInst);

    return OutMpcInst != nullptr;
}
} // namespace

// T-ENG-18: Real /Game/Maps/Tests/CameraFloorTest traversal & /Game/Maps/HomeValley 8 radial legs + cliff/rock orbit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameCameraFloorTestAndValleyFlightTest,
                                 "Murim.Game.Camera.T_ENG_18_CameraFloorTestAndValleyFlight",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FMurimGameCameraFloorTestAndValleyFlightTest::RunTest(const FString& Parameters)
{
    (void)Parameters;

    // 1. Load real /Game/Maps/Tests/CameraFloorTest and drive across slope, 60m cliff, and rock geometry.
    {
        UWorld* FloorTestWorld = nullptr;
        AMurimCameraPawn* Pawn = nullptr;
        UMaterialParameterCollectionInstance* MpcInst = nullptr;
        ON_SCOPE_EXIT
        {
            if (FloorTestWorld)
            {
                if (GEngine)
                {
                    GEngine->DestroyWorldContext(FloorTestWorld);
                }
                FloorTestWorld->DestroyWorld(false);
            }
        };

        if (!CreateStreamedCameraTestWorld(*this, TEXT("/Game/Maps/Tests/CameraFloorTest"),
                                           TEXT("T_ENG_18_CameraFloorTestWorld"), FloorTestWorld, Pawn, MpcInst))
        {
            return false;
        }

        FBox CollisionBounds(ForceInit);
        for (TActorIterator<AActor> It(FloorTestWorld); It; ++It)
        {
            const AActor* Actor = *It;
            if (!Actor || Actor == Pawn)
            {
                continue;
            }
            TArray<UPrimitiveComponent*> Prims;
            Actor->GetComponents<UPrimitiveComponent>(Prims);
            for (const UPrimitiveComponent* Prim : Prims)
            {
                if (Prim && Prim->IsCollisionEnabled() &&
                    (Prim->GetCollisionResponseToChannel(ECC_MurimGround) == ECR_Block ||
                     Prim->GetCollisionResponseToChannel(ECC_MurimCameraFloor) == ECR_Block))
                {
                    CollisionBounds += Prim->Bounds.GetBox();
                }
            }
        }
        if (!CollisionBounds.IsValid)
        {
            for (TActorIterator<AActor> It(FloorTestWorld); It; ++It)
            {
                const AActor* Actor = *It;
                if (!Actor || Actor == Pawn)
                {
                    continue;
                }
                TArray<UPrimitiveComponent*> Prims;
                Actor->GetComponents<UPrimitiveComponent>(Prims);
                AddInfo(FString::Printf(TEXT("T-ENG-18 CameraFloorTest actor: %s (%s), Prims=%d"),
                                        *Actor->GetName(), *Actor->GetClass()->GetName(), Prims.Num()));
                for (const UPrimitiveComponent* Prim : Prims)
                {
                    AddInfo(FString::Printf(
                        TEXT("  Prim=%s ColEnabled=%d Ground=%d CamFloor=%d WorldStatic=%d Profile=%s BoxExtent=%s"),
                        *Prim->GetName(), int32(Prim->GetCollisionEnabled()),
                        int32(Prim->GetCollisionResponseToChannel(ECC_MurimGround)),
                        int32(Prim->GetCollisionResponseToChannel(ECC_MurimCameraFloor)),
                        int32(Prim->GetCollisionResponseToChannel(ECC_WorldStatic)),
                        *Prim->GetCollisionProfileName().ToString(),
                        *Prim->Bounds.BoxExtent.ToCompactString()));
                }
            }
        }
        TestTrue(TEXT("T-ENG-18 CameraFloorTest contains collision geometry"), CollisionBounds.IsValid != 0);

        if (CollisionBounds.IsValid)
        {
            const double StartX = CollisionBounds.Min.X + 2000.0;
            const double MidY = CollisionBounds.GetCenter().Y;
            Pawn->SetPoseWithPitch(FVector2D(StartX, MidY), 0.0, 4000.0, -12.0);
            Pawn->ClearPendingInput();

            VerifyFloorFlightLeg(*this, FloorTestWorld, Pawn, MpcInst, FVector2D(1.0, 0.0), 720,
                                 TEXT("T-ENG-18 CameraFloorTest forward"));
            VerifyFloorFlightLeg(*this, FloorTestWorld, Pawn, MpcInst, FVector2D(-1.0, 0.0), 720,
                                 TEXT("T-ENG-18 CameraFloorTest backward"));
        }
    }

    // 2. Load real /Game/Maps/HomeValley: 8 radial legs (N, NE, E, SE, S, SW, W, NW) at Arm=4000, 12 deg tilt, Shift.
    UWorld* ValleyWorld = nullptr;
    AMurimCameraPawn* ValleyPawn = nullptr;
    UMaterialParameterCollectionInstance* ValleyMpc = nullptr;
    ON_SCOPE_EXIT
    {
        if (ValleyWorld)
        {
            if (GEngine)
            {
                GEngine->DestroyWorldContext(ValleyWorld);
            }
            ValleyWorld->DestroyWorld(false);
        }
    };

    if (!CreateStreamedCameraTestWorld(*this, TEXT("/Game/Maps/HomeValley"), TEXT("T_ENG_18_HomeValleyFlightWorld"),
                                       ValleyWorld, ValleyPawn, ValleyMpc))
    {
        return false;
    }

    struct FRadialLeg
    {
        const TCHAR* Name;
        double YawDeg;
    };
    const FRadialLeg Legs[8] = {
        {TEXT("N"), 0.0},    {TEXT("NE"), 45.0},  {TEXT("E"), 90.0},   {TEXT("SE"), 135.0},
        {TEXT("S"), 180.0},  {TEXT("SW"), 225.0}, {TEXT("W"), 270.0},  {TEXT("NW"), 315.0},
    };

    for (const FRadialLeg& Leg : Legs)
    {
        ValleyPawn->SetPoseWithPitch(FVector2D(-22000.0, 0.0), Leg.YawDeg, 4000.0, -12.0);
        const FString Label = FString::Printf(TEXT("T-ENG-18 HomeValley leg %s"), Leg.Name);
        if (!VerifyFloorFlightLeg(*this, ValleyWorld, ValleyPawn, ValleyMpc, FVector2D(1.0, 0.0), 450, Label))
        {
            return false;
        }
    }

    // 3. Orbit + zoom around a fixed focus near placed RockISMC / cliff geometry on HomeValley.
    FVector2D RockFocus(-22000.0, 0.0);
    bool bFoundRock = false;
    double BestDistSq = TNumericLimits<double>::Max();
    for (TActorIterator<AActor> It(ValleyWorld); It; ++It)
    {
        TArray<UInstancedStaticMeshComponent*> Ismcs;
        (*It)->GetComponents<UInstancedStaticMeshComponent>(Ismcs);
        for (const UInstancedStaticMeshComponent* Ismc : Ismcs)
        {
            if (!Ismc || !Ismc->GetName().Contains(TEXT("Rock")))
            {
                continue;
            }
            const int32 Count = Ismc->GetInstanceCount();
            for (int32 Idx = 0; Idx < Count; ++Idx)
            {
                FTransform InstXf;
                if (Ismc->GetInstanceTransform(Idx, InstXf, true))
                {
                    const FVector Loc = InstXf.GetLocation();
                    const FVector2D CandidateXY(Loc.X, Loc.Y);
                    if (ValleyPawn->GetRig().GetBoundsValue(CandidateXY) < 0.75)
                    {
                        const double DistSq = FVector2D::DistSquared(CandidateXY, FVector2D(-22000.0, 0.0));
                        if (DistSq < BestDistSq)
                        {
                            BestDistSq = DistSq;
                            RockFocus = CandidateXY + FVector2D(-1500.0, 0.0);
                            bFoundRock = true;
                        }
                    }
                }
            }
        }
    }
    TestTrue(TEXT("T-ENG-18 located placed RockISMC instance inside HomeValley bounds"), bFoundRock);

    ValleyPawn->SetPoseWithPitch(RockFocus, 0.0, 4000.0, -12.0);
    for (int32 Step = 0; Step < 360; ++Step)
    {
        FMurimCameraRigInput Idle;
        ValleyPawn->SetContinuousInput(Idle);
        ValleyPawn->AddOrbitDeltaCounts(FVector2D(8.0, 0.0));
        if (Step < 60)
        {
            ValleyPawn->AddWheelNotches(-0.5);
        }
        else if (Step >= 180 && Step < 240)
        {
            ValleyPawn->AddWheelNotches(0.5);
        }
        ValleyPawn->Tick(1.0f / 60.0f);

        const FString StepLabel = FString::Printf(TEXT("T-ENG-18 Rock orbit/zoom step %d"), Step);
        if (!VerifySingleCameraStepInvariants(*this, ValleyWorld, ValleyPawn, ValleyMpc, StepLabel))
        {
            return false;
        }
    }

    return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
