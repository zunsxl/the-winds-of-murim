#include "Camera/MurimCameraPawn.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SceneComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/SkyLight.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/WorldSettings.h"
#include "Landscape.h"
#include "MaterialShared.h"
#include "Materials/Material.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#include "Misc/ScopeExit.h"
#include "NiagaraComponent.h"
#include "NiagaraDataInterfaceTexture.h"
#include "NiagaraDataSet.h"
#include "NiagaraDataSetAccessor.h"
#include "NiagaraEmitter.h"
#include "NiagaraEmitterHandle.h"
#include "NiagaraEmitterInstance.h"
#include "NiagaraScript.h"
#include "NiagaraSystem.h"
#include "NiagaraSystemInstance.h"
#include "NiagaraSystemInstanceController.h"
#include "RenderingThread.h"
#include "Sim/MurimSimTypes.h"
#include "Sky/MurimSkyDirector.h"
#include "TextureResource.h"
#include "UObject/Package.h"
#include "World/MurimWorldConfigs.h"
#include "World/MurimWorldSubsystem.h"

#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "MaterialShared.h"
#include "Materials/Material.h"
#include "Materials/MaterialExpression.h"
#include "Materials/MaterialExpressionMaterialFunctionCall.h"
#include "Materials/MaterialExpressionSkyAtmosphereViewLuminance.h"
#include "Materials/MaterialExpressionTime.h"
#include "Materials/MaterialFunctionInterface.h"
#include "Materials/MaterialInterface.h"
#include "ShaderCompiler.h"
#endif

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
constexpr EAutomationTestFlags SkyTestFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter;

double AngleBetweenDeg(const FVector& A, const FVector& B)
{
    const FVector NormA = A.GetSafeNormal();
    const FVector NormB = B.GetSafeNormal();
    const double Dot = FMath::Clamp(FVector::DotProduct(NormA, NormB), -1.0, 1.0);
    return FMath::RadiansToDegrees(FMath::Acos(Dot));
}

FVector ExpectedDirectionAtSouthElevation(double PeakElevationDeg)
{
    const double Rad = FMath::DegreesToRadians(PeakElevationDeg);
    return FVector(-FMath::Cos(Rad), 0.0, FMath::Sin(Rad));
}

UDirectionalLightComponent* GetDirLightComp(const ADirectionalLight* LightActor)
{
    return LightActor ? Cast<UDirectionalLightComponent>(LightActor->GetLightComponent()) : nullptr;
}

struct FMurimSkyTestHarness
{
    UWorld* World = nullptr;
    UMurimWorldSubsystem* Subsystem = nullptr;
    AMurimSkyDirector* Director = nullptr;
    ADirectionalLight* SunLight = nullptr;
    ADirectionalLight* MoonLight = nullptr;
    AExponentialHeightFog* HeightFog = nullptr;
    APostProcessVolume* PostProcess = nullptr;
    AActor* SkyDomeActor = nullptr;
    UMaterialParameterCollectionInstance* MpcInst = nullptr;
};

bool CreateSkyTestHarness(FAutomationTestBase& Test, FMurimSkyTestHarness& Out)
{
    Out.World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MurimSkyDirectorTestWorld"));
    Test.TestNotNull(TEXT("T-ENG-09 created isolated test world"), Out.World);
    if (!Out.World)
    {
        return false;
    }

    Out.Subsystem = Out.World->GetSubsystem<UMurimWorldSubsystem>();
    Test.TestNotNull(TEXT("T-ENG-09 world subsystem initialized"), Out.Subsystem);
    if (!Out.Subsystem)
    {
        return false;
    }

    Out.SunLight = Out.World->SpawnActor<ADirectionalLight>();
    Out.MoonLight = Out.World->SpawnActor<ADirectionalLight>();
    Out.HeightFog = Out.World->SpawnActor<AExponentialHeightFog>(FVector(0.0, 0.0, 500.0), FRotator::ZeroRotator);
    Out.PostProcess = Out.World->SpawnActor<APostProcessVolume>();
    Out.SkyDomeActor = Out.World->SpawnActor<AActor>();
    Out.Director = Out.World->SpawnActor<AMurimSkyDirector>();

    if (!Out.SunLight || !Out.MoonLight || !Out.HeightFog || !Out.PostProcess || !Out.SkyDomeActor || !Out.Director)
    {
        Test.AddError(TEXT("T-ENG-09 failed to spawn required sky test actors"));
        return false;
    }

    Out.Director->SunLight = Out.SunLight;
    Out.Director->MoonLight = Out.MoonLight;
    Out.Director->HeightFog = Out.HeightFog;
    Out.Director->PostProcessVolume = Out.PostProcess;
    Out.Director->SkyDomeActor = Out.SkyDomeActor;

    Out.World->InitializeActorsForPlay(FURL());
    if (AWorldSettings* WS = Out.World->GetWorldSettings())
    {
        WS->NotifyBeginPlay();
    }

    if (Test.TestTrue(TEXT("T-ENG-09 /Game/World/MPC_World exists"),
                      FPackageName::DoesPackageExist(TEXT("/Game/World/MPC_World"))))
    {
        UMaterialParameterCollection* Mpc =
            LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/World/MPC_World.MPC_World"));
        Test.TestNotNull(TEXT("T-ENG-09 MPC_World asset loaded"), Mpc);
        if (Mpc)
        {
            Out.MpcInst = Out.World->GetParameterCollectionInstance(Mpc);
            Test.TestNotNull(TEXT("T-ENG-09 MPC_World instance valid"), Out.MpcInst);
        }
    }

    return true;
}

void VerifyMpcSkyIfPresent(FAutomationTestBase& Test, UMaterialParameterCollectionInstance* MpcInst,
                           const FMurimSkyState& Expected, const TCHAR* Context)
{
    if (!MpcInst)
    {
        return;
    }

    auto CheckScalar = [&](const TCHAR* Name, float Val)
    {
        float Actual = 0.0f;
        Test.TestTrue(FString::Printf(TEXT("%s MPC %s exists"), Context, Name),
                      MpcInst->GetScalarParameterValue(FName(Name), Actual));
        Test.TestTrue(FString::Printf(TEXT("%s MPC %s matches (%.4f vs %.4f)"), Context, Name, Actual, Val),
                      FMath::IsNearlyEqual(Actual, Val, 1e-3f));
    };

    CheckScalar(TEXT("MistAmount"), Expected.MistAmount);
    CheckScalar(TEXT("CloudCover"), Expected.CloudCover);
    CheckScalar(TEXT("CloudFair"), Expected.CloudFair);
    CheckScalar(TEXT("CloudDeck"), Expected.CloudDeck);
    CheckScalar(TEXT("CloudPrecip"), Expected.CloudPrecip);
    CheckScalar(TEXT("NightAmount"), Expected.NightAmount);

    FLinearColor ActualMoonDir = FLinearColor::Black;
    Test.TestTrue(FString::Printf(TEXT("%s MPC MoonDir exists"), Context),
                  MpcInst->GetVectorParameterValue(FName(TEXT("MoonDir")), ActualMoonDir));
    const FVector ActualVec(ActualMoonDir.R, ActualMoonDir.G, ActualMoonDir.B);
    Test.TestTrue(FString::Printf(TEXT("%s MPC MoonDir direction matches"), Context),
                  AngleBetweenDeg(ActualVec, Expected.MoonDir) <= 0.1);
}

void VerifyCelestialDirections(FAutomationTestBase& Test, FMurimSkyTestHarness& Harness)
{
    const FMurimLookConfig DefaultLook;
    const FVector East(0.0, 1.0, 0.0);
    const FVector West(0.0, -1.0, 0.0);
    const FVector SunPeak = ExpectedDirectionAtSouthElevation(58.0);
    const FVector MoonPeak = ExpectedDirectionAtSouthElevation(50.0);

    // Ensure Clear weather in Spring for direction & illuminance checks.
    const int32 SeasonTicks = Harness.Subsystem->GetClockConfig().DaysPerSeason * Murim::TicksPerDay;
    const TPair<Murim::EWeather, int32> ClearSpell[] = {
        TPair<Murim::EWeather, int32>(Murim::EWeather::Clear, SeasonTicks),
    };
    Harness.Subsystem->DevSetSeasonSpells(Murim::ESeason::Spring, ClearSpell, Murim::EWeather::Clear);

    const int32 SunTicks[3] = {0, 8000, 16000};
    const FVector SunTargets[3] = {East, SunPeak, West};
    for (int32 Idx = 0; Idx < 3; ++Idx)
    {
        Harness.Subsystem->DevSetTime(1, Murim::ESeason::Spring, 1, SunTicks[Idx]);
        Harness.Director->Tick(0.0f);
        const FMurimSkyState& State = Harness.Director->GetLastSkyState();
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 SunDir at tick %d within 0.1 deg"), SunTicks[Idx]),
                      AngleBetweenDeg(State.SunDir, SunTargets[Idx]) <= 0.1);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 SunLight forward == -SunDir at tick %d"), SunTicks[Idx]),
                      AngleBetweenDeg(Harness.SunLight->GetActorForwardVector(), -State.SunDir) <= 0.1);
    }

    // Moon at 16,000 and 20,000 via DevSetTime, and 24,000 via EvaluateSkyState (plus 23,999 via DevSetTime).
    const int32 MoonTicks[2] = {16000, 20000};
    const FVector MoonTargets[2] = {East, MoonPeak};
    for (int32 Idx = 0; Idx < 2; ++Idx)
    {
        Harness.Subsystem->DevSetTime(1, Murim::ESeason::Spring, 1, MoonTicks[Idx]);
        Harness.Director->Tick(0.0f);
        const FMurimSkyState& State = Harness.Director->GetLastSkyState();
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 MoonDir at tick %d within 0.1 deg"), MoonTicks[Idx]),
                      AngleBetweenDeg(State.MoonDir, MoonTargets[Idx]) <= 0.1);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 MoonLight forward == -MoonDir at tick %d"), MoonTicks[Idx]),
                      AngleBetweenDeg(Harness.MoonLight->GetActorForwardVector(), -State.MoonDir) <= 0.1);
    }

    Murim::FCalendarDate Date24k;
    Date24k.TickOfDay = 24000;
    const FMurimSkyState State24k =
        AMurimSkyDirector::EvaluateSkyState(Date24k, Murim::FSeasonBlend(), Murim::FWeatherSample(), DefaultLook);
    Test.TestTrue(TEXT("T-ENG-09 MoonDir at tick 24000 is West horizon within 0.1 deg"),
                  AngleBetweenDeg(State24k.MoonDir, West) <= 0.1);

    Harness.Subsystem->DevSetTime(1, Murim::ESeason::Spring, 1, 23999);
    Harness.Director->Tick(0.0f);
    const FMurimSkyState& State23999 = Harness.Director->GetLastSkyState();
    Test.TestTrue(TEXT("T-ENG-09 MoonDir at tick 23999 near West horizon within 0.1 deg"),
                  AngleBetweenDeg(State23999.MoonDir, West) <= 0.1);
    Test.TestTrue(TEXT("T-ENG-09 MoonLight forward == -MoonDir at tick 23999"),
                  AngleBetweenDeg(Harness.MoonLight->GetActorForwardVector(), -State23999.MoonDir) <= 0.1);

    // Daytime MoonDir travels below the horizon: West at 0, nadir (-MoonPeak) at 8,000, East at 15,999.
    const int32 DayMoonTicks[3] = {0, 8000, 15999};
    const FVector DayMoonTargets[3] = {West, -MoonPeak, East};
    for (int32 Idx = 0; Idx < 3; ++Idx)
    {
        Harness.Subsystem->DevSetTime(1, Murim::ESeason::Spring, 1, DayMoonTicks[Idx]);
        Harness.Director->Tick(0.0f);
        const FMurimSkyState& State = Harness.Director->GetLastSkyState();
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 daytime MoonDir at tick %d within 0.1 deg"), DayMoonTicks[Idx]),
                      AngleBetweenDeg(State.MoonDir, DayMoonTargets[Idx]) <= 0.1);
        Test.TestTrue(
            FString::Printf(TEXT("T-ENG-09 daytime MoonLight forward == -MoonDir at tick %d"), DayMoonTicks[Idx]),
            AngleBetweenDeg(Harness.MoonLight->GetActorForwardVector(), -State.MoonDir) <= 0.1);
    }
}

void VerifyExclusivityHorizonFadeAndMoonLux(FAutomationTestBase& Test, FMurimSkyTestHarness& Harness)
{
    const FMurimLookConfig DefaultLook;
    const Murim::FSeasonBlend NoBlend;
    const Murim::FWeatherSample ClearWeather;

    for (int32 Tick = 0; Tick <= Murim::TicksPerDay; Tick += 50)
    {
        Murim::FCalendarDate Date;
        Date.TickOfDay = Tick;
        const FMurimSkyState State = AMurimSkyDirector::EvaluateSkyState(Date, NoBlend, ClearWeather, DefaultLook);

        Test.TestFalse(FString::Printf(TEXT("T-ENG-09 at most one key light non-zero at tick %d"), Tick),
                       State.SunLux > 0.0f && State.MoonLux > 0.0f);
        if (Tick >= 16000)
        {
            Test.TestEqual(FString::Printf(TEXT("T-ENG-09 Sun strictly zero at tick %d"), Tick), State.SunLux, 0.0f);
        }
        if (Tick <= 16000)
        {
            Test.TestEqual(FString::Printf(TEXT("T-ENG-09 Moon strictly zero at tick %d"), Tick), State.MoonLux, 0.0f);
        }

        const double SunElevDeg = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(State.SunDir.Z, -1.0, 1.0)));
        const double MoonElevDeg = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(State.MoonDir.Z, -1.0, 1.0)));
        if (Tick > 0 && Tick < 16000 && SunElevDeg >= 2.0)
        {
            Test.TestTrue(FString::Printf(TEXT("T-ENG-09 Sun HorizonFade == 1 above 2 deg (tick %d)"), Tick),
                          FMath::IsNearlyEqual(State.SunHorizonFade, 1.0f, 1e-5f));
        }
        if (Tick > 16000 && Tick < 24000 && MoonElevDeg >= 2.0)
        {
            Test.TestTrue(FString::Printf(TEXT("T-ENG-09 Moon HorizonFade == 1 above 2 deg (tick %d)"), Tick),
                          FMath::IsNearlyEqual(State.MoonHorizonFade, 1.0f, 1e-5f));
        }
    }

    UDirectionalLightComponent* SunComp = GetDirLightComp(Harness.SunLight);
    UDirectionalLightComponent* MoonComp = GetDirLightComp(Harness.MoonLight);
    Test.TestNotNull(TEXT("T-ENG-09 SunLight light component valid"), SunComp);
    Test.TestNotNull(TEXT("T-ENG-09 MoonLight light component valid"), MoonComp);
    if (!SunComp || !MoonComp)
    {
        return;
    }

    const TPair<Murim::EWeather, int32> ClearSpring[] = {
        TPair<Murim::EWeather, int32>(Murim::EWeather::Clear, 144000),
    };
    const int32 NightTicks[3] = {16500, 20000, 23500};
    for (int32 Tick : NightTicks)
    {
        Harness.Subsystem->DevSetTime(1, Murim::ESeason::Spring, 1, Tick);
        Harness.Subsystem->DevSetSeasonSpells(Murim::ESeason::Spring, ClearSpring, Murim::EWeather::Clear);
        Harness.Director->Tick(0.0f);
        Test.TestEqual(FString::Printf(TEXT("T-ENG-09 Sun intensity 0 at tick %d"), Tick), SunComp->Intensity, 0.0f);
        Test.TestFalse(FString::Printf(TEXT("T-ENG-09 Sun shadows off at tick %d"), Tick), SunComp->CastShadows != 0);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 Moon illuminance == 0.6 lux at tick %d"), Tick),
                      FMath::IsNearlyEqual(MoonComp->Intensity, 0.6f, 1e-4f));
        Test.TestEqual(FString::Printf(TEXT("T-ENG-09 Moon temp == 8000 K at tick %d"), Tick), MoonComp->Temperature,
                       8000.0f);
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 Moon shadows on at tick %d"), Tick), MoonComp->CastShadows != 0);
    }
}

void VerifyMoodKeysAndSeasonBlend(FAutomationTestBase& Test, FMurimSkyTestHarness& Harness)
{
    struct FExpectedMoodKey
    {
        int32 Tick;
        bool bIsNight;
        float Lux;
        float TempK;
        float Fog;
        float Sat;
        float Exp;
    };

    // Spring mood rows from §3.6.2 (Dawn=1000, Day=8000, Dusk=15000, Night=20000).
    const FExpectedMoodKey SpringKeys[4] = {
        {1000, false, 25000.0f, 4000.0f, 0.015f, 1.00f, 0.0f},
        {8000, false, 90000.0f, 5600.0f, 0.008f, 1.00f, 0.0f},
        {15000, false, 22000.0f, 3400.0f, 0.010f, 1.00f, -0.3f},
        {20000, true, 0.6f, 8000.0f, 0.008f, 0.75f, -2.2f},
    };

    const TPair<Murim::EWeather, int32> ClearSpring[] = {
        TPair<Murim::EWeather, int32>(Murim::EWeather::Clear, 144000),
    };
    for (const FExpectedMoodKey& Key : SpringKeys)
    {
        Harness.Subsystem->DevSetTime(1, Murim::ESeason::Spring, 1, Key.Tick);
        Harness.Subsystem->DevSetSeasonSpells(Murim::ESeason::Spring, ClearSpring, Murim::EWeather::Clear);
        Harness.Director->Tick(0.0f);

        ADirectionalLight* ActiveLight = Key.bIsNight ? Harness.MoonLight : Harness.SunLight;
        UDirectionalLightComponent* ActiveComp = GetDirLightComp(ActiveLight);
        Test.TestNotNull(FString::Printf(TEXT("T-ENG-09 key tick %d active light component"), Key.Tick), ActiveComp);
        if (!ActiveComp)
        {
            return;
        }
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 key tick %d lux"), Key.Tick),
                      FMath::IsNearlyEqual(ActiveComp->Intensity, Key.Lux, 1e-2f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 key tick %d temp"), Key.Tick),
                      FMath::IsNearlyEqual(ActiveComp->Temperature, Key.TempK, 1e-2f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 key tick %d fogDensity"), Key.Tick),
                      FMath::IsNearlyEqual(Harness.HeightFog->GetComponent()->FogDensity, Key.Fog, 1e-5f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 key tick %d saturation"), Key.Tick),
                      FMath::IsNearlyEqual(Harness.PostProcess->Settings.ColorSaturation.X, Key.Sat, 1e-4f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 key tick %d exposureBias"), Key.Tick),
                      FMath::IsNearlyEqual(Harness.PostProcess->Settings.AutoExposureBias, Key.Exp, 1e-4f));
    }

    // Halfway through Spring -> Summer season blend (Permille == 500 -> mean of Spring and Summer).
    const FMurimLookConfig DefaultLook;
    const FExpectedMoodKey MeanKeys[4] = {
        {1000, false, 25000.0f, 4100.0f, 0.0135f, 1.00f, 0.0f},
        {8000, false, 95000.0f, 5700.0f, 0.0070f, 1.025f, 0.0f},
        {15000, false, 22000.0f, 3500.0f, 0.0090f, 1.025f, -0.3f},
        {20000, true, 0.6f, 8000.0f, 0.0070f, 0.75f, -2.2f},
    };
    const Murim::FSeasonBlend HalfBlend{Murim::ESeason::Spring, Murim::ESeason::Summer, 500};
    for (const FExpectedMoodKey& Key : MeanKeys)
    {
        Murim::FCalendarDate Date;
        Date.TickOfDay = Key.Tick;
        const FMurimSkyState State =
            AMurimSkyDirector::EvaluateSkyState(Date, HalfBlend, Murim::FWeatherSample(), DefaultLook);
        const float ActualLux = Key.bIsNight ? State.MoonLux : State.SunLux;
        const float ActualTemp = Key.bIsNight ? State.MoonTempK : State.SunTempK;
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 season blend mean lux at tick %d"), Key.Tick),
                      FMath::IsNearlyEqual(ActualLux, Key.Lux, 1e-2f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 season blend mean temp at tick %d"), Key.Tick),
                      FMath::IsNearlyEqual(ActualTemp, Key.TempK, 1e-2f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 season blend mean fog at tick %d"), Key.Tick),
                      FMath::IsNearlyEqual(State.FogDensity, Key.Fog, 1e-5f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 season blend mean sat at tick %d"), Key.Tick),
                      FMath::IsNearlyEqual(State.Saturation, Key.Sat, 1e-4f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 season blend mean exp at tick %d"), Key.Tick),
                      FMath::IsNearlyEqual(State.ExposureBias, Key.Exp, 1e-4f));
    }

    // Drive subsystem to exact halfway season blend tick (Day 6, TickOfDay 6000 -> 126,000 ticks into Spring).
    Harness.Subsystem->DevSetTime(1, Murim::ESeason::Spring, 6, 6000);
    Harness.Subsystem->DevSetSeasonSpells(Murim::ESeason::Spring, ClearSpring, Murim::EWeather::Clear);
    Harness.Director->Tick(0.0f);
    Test.TestEqual(TEXT("T-ENG-09 subsystem SeasonBlend.Permille == 500 at Day 6 tick 6000"),
                   Harness.Subsystem->GetSeasonBlend().Permille, 500);
    Murim::FCalendarDate SpringDay6;
    SpringDay6.Season = Murim::ESeason::Spring;
    SpringDay6.Day = 6;
    SpringDay6.TickOfDay = 6000;
    const FMurimSkyState SpringState = AMurimSkyDirector::EvaluateSkyState(
        SpringDay6, {Murim::ESeason::Spring, Murim::ESeason::Spring, 0}, Murim::FWeatherSample(), DefaultLook);
    const FMurimSkyState SummerState = AMurimSkyDirector::EvaluateSkyState(
        SpringDay6, {Murim::ESeason::Summer, Murim::ESeason::Summer, 0}, Murim::FWeatherSample(), DefaultLook);
    UDirectionalLightComponent* SunComp = GetDirLightComp(Harness.SunLight);
    Test.TestNotNull(TEXT("T-ENG-09 SunLight component valid for season blend check"), SunComp);
    if (!SunComp)
    {
        return;
    }
    Test.TestTrue(TEXT("T-ENG-09 applied SunLux equals season mean on Day 6 tick 6000"),
                  FMath::IsNearlyEqual(SunComp->Intensity, 0.5f * (SpringState.SunLux + SummerState.SunLux), 1e-1f));
    Test.TestTrue(TEXT("T-ENG-09 applied FogDensity equals season mean on Day 6 tick 6000"),
                  FMath::IsNearlyEqual(Harness.HeightFog->GetComponent()->FogDensity,
                                       0.5f * (SpringState.FogDensity + SummerState.FogDensity), 1e-5f));
}

void VerifyWeatherTargetsTransitionsAndNightVisibility(FAutomationTestBase& Test, FMurimSkyTestHarness& Harness)
{
    // Install Winter spells aligned with days 1..5: Clear, Overcast, Rain, Mist, Snow.
    const TPair<Murim::EWeather, int32> WinterSpells[] = {
        TPair<Murim::EWeather, int32>(Murim::EWeather::Clear, 24000),
        TPair<Murim::EWeather, int32>(Murim::EWeather::Overcast, 24000),
        TPair<Murim::EWeather, int32>(Murim::EWeather::Rain, 24000),
        TPair<Murim::EWeather, int32>(Murim::EWeather::Mist, 24000),
        TPair<Murim::EWeather, int32>(Murim::EWeather::Snow, 48000),
    };
    Harness.Subsystem->DevSetTime(1, Murim::ESeason::Winter, 1, 8000);
    Harness.Subsystem->DevSetSeasonSpells(Murim::ESeason::Winter, WinterSpells, Murim::EWeather::Clear);

    struct FExpectedWeatherCase
    {
        int32 Day;
        const TCHAR* Name;
        float CloudCover;
        float CloudFair;
        float CloudDeck;
        float CloudPrecip;
        float MistAmount;
        float LuxScale;
        float FogAdd;
        float SatScale;
        float ExpAdd;
        float ExpectedNightStarVis;
    };

    const FExpectedWeatherCase Cases[5] = {
        {1, TEXT("Clear"), 0.15f, 1.0f, 0.0f, 0.0f, 0.0f, 1.00f, 0.000f, 1.00f, 0.0f, 1.0f},
        {2, TEXT("Overcast"), 0.95f, 0.0f, 1.0f, 0.0f, 0.0f, 0.25f, 0.004f, 0.90f, -0.2f, 0.0f},
        {3, TEXT("Rain"), 1.00f, 0.0f, 0.0f, 1.0f, 0.0f, 0.15f, 0.012f, 0.85f, -0.3f, 0.0f},
        {4, TEXT("Mist"), 0.15f, 1.0f, 0.0f, 0.0f, 1.0f, 0.70f, 0.000f, 0.95f, 0.0f, 1.0f},
        {5, TEXT("Snow"), 1.00f, 0.0f, 0.0f, 1.0f, 0.0f, 0.30f, 0.010f, 0.85f, 0.1f, 0.0f},
    };

    UDirectionalLightComponent* SunComp = GetDirLightComp(Harness.SunLight);
    Test.TestNotNull(TEXT("T-ENG-09 SunLight component valid for weather check"), SunComp);
    if (!SunComp)
    {
        return;
    }

    // Winter Day (8000): keyLux=70000, fogDensity=0.008, saturation=0.90, exposureBias=0.0
    for (const FExpectedWeatherCase& Case : Cases)
    {
        Harness.Subsystem->DevSetTime(1, Murim::ESeason::Winter, Case.Day, 8000);
        Harness.Subsystem->DevSetSeasonSpells(Murim::ESeason::Winter, WinterSpells, Murim::EWeather::Clear);
        Harness.Director->Tick(0.0f);
        const FMurimSkyState& State = Harness.Director->GetLastSkyState();
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s CloudCover"), Case.Name),
                      FMath::IsNearlyEqual(State.CloudCover, Case.CloudCover, 1e-4f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s CloudFair"), Case.Name),
                      FMath::IsNearlyEqual(State.CloudFair, Case.CloudFair, 1e-4f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s CloudDeck"), Case.Name),
                      FMath::IsNearlyEqual(State.CloudDeck, Case.CloudDeck, 1e-4f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s CloudPrecip"), Case.Name),
                      FMath::IsNearlyEqual(State.CloudPrecip, Case.CloudPrecip, 1e-4f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s MistAmount"), Case.Name),
                      FMath::IsNearlyEqual(State.MistAmount, Case.MistAmount, 1e-4f));

        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s SunLux"), Case.Name),
                      FMath::IsNearlyEqual(SunComp->Intensity, 70000.0f * Case.LuxScale, 1e-1f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s FogDensity"), Case.Name),
                      FMath::IsNearlyEqual(Harness.HeightFog->GetComponent()->FogDensity, 0.008f + Case.FogAdd, 1e-5f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s SecondFogDensity"), Case.Name),
                      FMath::IsNearlyEqual(Harness.HeightFog->GetComponent()->SecondFogData.FogDensity,
                                           0.05f * Case.MistAmount, 1e-5f));
        Test.TestTrue(
            FString::Printf(TEXT("T-ENG-09 %s Saturation"), Case.Name),
            FMath::IsNearlyEqual(Harness.PostProcess->Settings.ColorSaturation.X, 0.90f * Case.SatScale, 1e-4f));
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s ExposureBias"), Case.Name),
                      FMath::IsNearlyEqual(Harness.PostProcess->Settings.AutoExposureBias, 0.0f + Case.ExpAdd, 1e-4f));

        VerifyMpcSkyIfPresent(Test, Harness.MpcInst, State, Case.Name);

        // Night star and moon visibility (NightAmount * CloudFair) at TickOfDay = 20000.
        Harness.Subsystem->DevSetTime(1, Murim::ESeason::Winter, Case.Day, 20000);
        Harness.Subsystem->DevSetSeasonSpells(Murim::ESeason::Winter, WinterSpells, Murim::EWeather::Clear);
        Harness.Director->Tick(0.0f);
        const FMurimSkyState& NightState = Harness.Director->GetLastSkyState();
        const float StarMoonVisibility = NightState.NightAmount * NightState.CloudFair;
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s NightAmount * CloudFair at 20000"), Case.Name),
                      FMath::IsNearlyEqual(StarMoonVisibility, Case.ExpectedNightStarVis, 1e-4f));
    }

    // Mist second fog layer geometry checks: height falloff 0.8 and world Z = 0 base (-500 offset).
    Test.TestTrue(TEXT("T-ENG-09 Mist second fog height falloff == 0.8"),
                  FMath::IsNearlyEqual(Harness.HeightFog->GetComponent()->SecondFogData.FogHeightFalloff, 0.8f, 1e-5f));
    Test.TestTrue(
        TEXT("T-ENG-09 Mist second fog height offset places base at world Z = 0"),
        FMath::IsNearlyEqual(Harness.HeightFog->GetComponent()->SecondFogData.FogHeightOffset, -500.0f, 1e-2f));

    // Halfway through Clear -> Overcast transition (1500 ticks into Day 2 -> BlendPermille = 500, smoothstep = 0.5).
    // Independently derive expected Winter Dawn->Day mood at TickOfDay=1500 (SunElev ~ 14.25 deg > 2 deg -> fade=1):
    //   Winter_Dawn: lux=20000, fog=0.012, sat=0.90, exp=0.0
    //   Winter_Day:  lux=70000, fog=0.008, sat=0.90, exp=0.0
    //   Clear mod:    luxScale=1.00, fogAdd=0.000, satScale=1.00, expAdd=0.0
    //   Overcast mod: luxScale=0.25, fogAdd=0.004, satScale=0.90, expAdd=-0.2
    Harness.Subsystem->DevSetTime(1, Murim::ESeason::Winter, 2, 1500);
    Harness.Subsystem->DevSetSeasonSpells(Murim::ESeason::Winter, WinterSpells, Murim::EWeather::Clear);
    Harness.Director->Tick(0.0f);
    Test.TestEqual(TEXT("T-ENG-09 halfway weather transition BlendPermille == 500"),
                   Harness.Subsystem->GetWeather().BlendPermille, 500);
    const FMurimSkyState& HalfWeather = Harness.Director->GetLastSkyState();
    Test.TestTrue(TEXT("T-ENG-09 halfway Clear->Overcast CloudCover == 0.55"),
                  FMath::IsNearlyEqual(HalfWeather.CloudCover, 0.55f, 1e-4f));
    Test.TestTrue(TEXT("T-ENG-09 halfway Clear->Overcast CloudFair == 0.50"),
                  FMath::IsNearlyEqual(HalfWeather.CloudFair, 0.50f, 1e-4f));
    Test.TestTrue(TEXT("T-ENG-09 halfway Clear->Overcast CloudDeck == 0.50"),
                  FMath::IsNearlyEqual(HalfWeather.CloudDeck, 0.50f, 1e-4f));

    const float MoodAlpha1500 = FMath::SmoothStep(0.0f, 1.0f, 500.0f / 7000.0f);
    const float ExpectedBaseSunLux = FMath::Lerp(20000.0f, 70000.0f, MoodAlpha1500);
    const float ExpectedBaseFog = FMath::Lerp(0.012f, 0.008f, MoodAlpha1500);
    const float ExpectedMidLux = ExpectedBaseSunLux * 0.625f;
    const float ExpectedMidFog = ExpectedBaseFog + 0.002f;
    const float ExpectedMidSat = 0.90f * 0.95f;
    const float ExpectedMidExp = -0.1f;

    Test.TestTrue(TEXT("T-ENG-09 halfway Clear->Overcast SunLux == 0.625 * base"),
                  FMath::IsNearlyEqual(SunComp->Intensity, ExpectedMidLux, 1e-1f));
    Test.TestTrue(TEXT("T-ENG-09 halfway Clear->Overcast FogDensity == base + 0.002"),
                  FMath::IsNearlyEqual(Harness.HeightFog->GetComponent()->FogDensity, ExpectedMidFog, 1e-5f));
    Test.TestTrue(TEXT("T-ENG-09 halfway Clear->Overcast Saturation == 0.90 * 0.95"),
                  FMath::IsNearlyEqual(Harness.PostProcess->Settings.ColorSaturation.X, ExpectedMidSat, 1e-4f));
    Test.TestTrue(TEXT("T-ENG-09 halfway Clear->Overcast ExposureBias == -0.1"),
                  FMath::IsNearlyEqual(Harness.PostProcess->Settings.AutoExposureBias, ExpectedMidExp, 1e-4f));
}

void VerifyPauseAndFastestNiagaraAndCloudTime(FAutomationTestBase& Test, FMurimSkyTestHarness& Harness)
{
    UNiagaraComponent* Rain = Harness.Director->GetRainComponent();
    UNiagaraComponent* Snow = Harness.Director->GetSnowComponent();
    UNiagaraComponent* Leaves = Harness.Director->GetLeavesComponent();
    Test.TestNotNull(TEXT("T-ENG-09 RainComponent exists"), Rain);
    Test.TestNotNull(TEXT("T-ENG-09 SnowComponent exists"), Snow);
    Test.TestNotNull(TEXT("T-ENG-09 LeavesComponent exists"), Leaves);
    if (!Rain || !Snow || !Leaves)
    {
        return;
    }

    // Initially Loading hold is active -> all three Niagara components must report paused.
    Test.TestTrue(TEXT("T-ENG-09 Rain paused under initial Loading hold"), Rain->IsPaused());
    Test.TestTrue(TEXT("T-ENG-09 Snow paused under initial Loading hold"), Snow->IsPaused());
    Test.TestTrue(TEXT("T-ENG-09 Leaves paused under initial Loading hold"), Leaves->IsPaused());

    // Clear Loading hold -> unpaused.
    Harness.Subsystem->SetHold(Murim::EHold::Loading, false);
    Test.TestFalse(TEXT("T-ENG-09 Rain unpaused when running"), Rain->IsPaused());
    Test.TestFalse(TEXT("T-ENG-09 Snow unpaused when running"), Snow->IsPaused());
    Test.TestFalse(TEXT("T-ENG-09 Leaves unpaused when running"), Leaves->IsPaused());

    // User pause -> all three paused and CloudTime holds.
    Harness.Subsystem->TogglePause();
    Test.TestTrue(TEXT("T-ENG-09 Rain paused on TogglePause"), Rain->IsPaused());
    Test.TestTrue(TEXT("T-ENG-09 Snow paused on TogglePause"), Snow->IsPaused());
    Test.TestTrue(TEXT("T-ENG-09 Leaves paused on TogglePause"), Leaves->IsPaused());

    const double PausedCloudTimeBefore = static_cast<double>(Harness.Subsystem->GetTick()) / 100.0;
    const double PausedAmbientBefore = Harness.Subsystem->GetAmbientSeconds();
    for (int32 Frame = 0; Frame < 60; ++Frame)
    {
        Harness.Subsystem->Tick(1.0f / 60.0f);
        Harness.Director->Tick(1.0f / 60.0f);
    }
    const double PausedCloudTimeAfter = static_cast<double>(Harness.Subsystem->GetTick()) / 100.0;
    Test.TestEqual(TEXT("T-ENG-09 CloudTime holds on pause"), PausedCloudTimeAfter, PausedCloudTimeBefore);
    Test.TestEqual(TEXT("T-ENG-09 AmbientSeconds holds on pause"), Harness.Subsystem->GetAmbientSeconds(),
                   PausedAmbientBefore);

    // Resume at Ordinary for 60 frames (1.0 s).
    Harness.Subsystem->TogglePause();
    Harness.Subsystem->SelectSpeed(Murim::EClockSpeed::Ordinary);
    Test.TestFalse(TEXT("T-ENG-09 Rain unpaused on resume"), Rain->IsPaused());
    Test.TestFalse(TEXT("T-ENG-09 Snow unpaused on resume"), Snow->IsPaused());
    Test.TestFalse(TEXT("T-ENG-09 Leaves unpaused on resume"), Leaves->IsPaused());

    const double OrdCloudBefore = static_cast<double>(Harness.Subsystem->GetTick()) / 100.0;
    const double OrdAmbientBefore = Harness.Subsystem->GetAmbientSeconds();
    for (int32 Frame = 0; Frame < 60; ++Frame)
    {
        Harness.Subsystem->Tick(1.0f / 60.0f);
        Harness.Director->Tick(1.0f / 60.0f);
    }
    const double OrdCloudDelta = static_cast<double>(Harness.Subsystem->GetTick()) / 100.0 - OrdCloudBefore;
    const double OrdAmbientDelta = Harness.Subsystem->GetAmbientSeconds() - OrdAmbientBefore;

    // Switch to Fastest for 60 frames (1.0 s): CloudTime 8x, Niagara/ambient delta unchanged.
    Harness.Subsystem->SelectSpeed(Murim::EClockSpeed::Fastest);
    Test.TestFalse(TEXT("T-ENG-09 Rain stays unpaused at Fastest"), Rain->IsPaused());
    Test.TestFalse(TEXT("T-ENG-09 Snow stays unpaused at Fastest"), Snow->IsPaused());
    Test.TestFalse(TEXT("T-ENG-09 Leaves stays unpaused at Fastest"), Leaves->IsPaused());
    Test.TestEqual(TEXT("T-ENG-09 Rain CustomTimeDilation unchanged"), Rain->GetCustomTimeDilation(), 1.0f);
    Test.TestEqual(TEXT("T-ENG-09 Snow CustomTimeDilation unchanged"), Snow->GetCustomTimeDilation(), 1.0f);
    Test.TestEqual(TEXT("T-ENG-09 Leaves CustomTimeDilation unchanged"), Leaves->GetCustomTimeDilation(), 1.0f);
    Test.TestEqual(TEXT("T-ENG-09 Director ActorTimeDilation unchanged"), Harness.Director->GetActorTimeDilation(),
                   1.0f);

    const double FastCloudBefore = static_cast<double>(Harness.Subsystem->GetTick()) / 100.0;
    const double FastAmbientBefore = Harness.Subsystem->GetAmbientSeconds();
    for (int32 Frame = 0; Frame < 60; ++Frame)
    {
        Harness.Subsystem->Tick(1.0f / 60.0f);
        Harness.Director->Tick(1.0f / 60.0f);
    }
    const double FastCloudDelta = static_cast<double>(Harness.Subsystem->GetTick()) / 100.0 - FastCloudBefore;
    const double FastAmbientDelta = Harness.Subsystem->GetAmbientSeconds() - FastAmbientBefore;

    Test.TestTrue(TEXT("T-ENG-09 Fastest CloudTime advances 8x Ordinary"),
                  FMath::IsNearlyEqual(FastCloudDelta, 8.0 * OrdCloudDelta, 0.05));
    Test.TestTrue(TEXT("T-ENG-09 Fastest ambient/Niagara real delta unchanged vs Ordinary"),
                  FMath::IsNearlyEqual(FastAmbientDelta, OrdAmbientDelta, 0.002));
}

bool HasTimeNodeInExpressions(TConstArrayView<TObjectPtr<UMaterialExpression>> Expressions,
                              TSet<const UMaterialFunctionInterface*>& Visited)
{
#if WITH_EDITOR
    for (UMaterialExpression* Expr : Expressions)
    {
        if (!Expr)
        {
            continue;
        }
        if (Expr->IsA<UMaterialExpressionTime>())
        {
            return true;
        }
        if (const UMaterialExpressionMaterialFunctionCall* FnCall = Cast<UMaterialExpressionMaterialFunctionCall>(Expr))
        {
            if (UMaterialFunctionInterface* Fn = FnCall->MaterialFunction; Fn && !Visited.Contains(Fn))
            {
                Visited.Add(Fn);
                if (HasTimeNodeInExpressions(Fn->GetExpressions(), Visited))
                {
                    return true;
                }
            }
        }
    }
#else
    (void)Expressions;
    (void)Visited;
#endif
    return false;
}

bool HasReadyPlatformResource(UMaterialInterface* Mat)
{
#if WITH_EDITOR
    const EShaderPlatform Platforms[2] = {SP_PCD3D_SM5, SP_PCD3D_SM6};
    for (EShaderPlatform Platform : Platforms)
    {
        if (const FMaterialResource* Res = Mat->GetMaterialResource(Platform))
        {
            if (Res->IsCompilationFinished() && Res->GetGameThreadShaderMap() && Res->IsGameThreadShaderMapComplete())
            {
                return true;
            }
        }
    }
#else
    (void)Mat;
#endif
    return false;
}

void VerifySingleSkyMaterialCompiled(FAutomationTestBase& Test, UMaterialInterface* Mat)
{
#if WITH_EDITOR
    if (!Mat || !FApp::CanEverRender())
    {
        return;
    }
    if (!HasReadyPlatformResource(Mat))
    {
        if (UMaterial* BaseMat = Mat->GetMaterial())
        {
            BaseMat->ForceRecompileForRendering(EMaterialShaderPrecompileMode::Synchronous);
        }
        if (Mat != Mat->GetMaterial())
        {
            Mat->ForceRecompileForRendering(EMaterialShaderPrecompileMode::Synchronous);
        }
        FAssetCompilingManager::Get().FinishAllCompilation();
        if (GShaderCompilingManager)
        {
            GShaderCompilingManager->FinishAllCompilation();
        }
    }
    const EShaderPlatform Platforms[2] = {SP_PCD3D_SM5, SP_PCD3D_SM6};
    int32 VerifiedCount = 0;
    for (EShaderPlatform Platform : Platforms)
    {
        FMaterialResource* Res = Mat->GetMaterialResource(Platform);
        if (!Res)
        {
            continue;
        }
        Res->FinishCompilation();
        if (!Res->GetGameThreadShaderMap() && Res->GetCompileErrors().Num() == 0)
        {
            continue;
        }
        ++VerifiedCount;
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s shader compilation finished"), *Mat->GetName()),
                      Res->IsCompilationFinished());
        Test.TestEqual(FString::Printf(TEXT("T-ENG-09 %s zero shader compile errors"), *Mat->GetName()),
                       Res->GetCompileErrors().Num(), 0);
        Test.TestNotNull(FString::Printf(TEXT("T-ENG-09 %s has GameThreadShaderMap"), *Mat->GetName()),
                         Res->GetGameThreadShaderMap());
        Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s GameThreadShaderMap complete"), *Mat->GetName()),
                      Res->IsGameThreadShaderMapComplete());
    }
    Test.TestTrue(FString::Printf(TEXT("T-ENG-09 %s has compiled MaterialResource"), *Mat->GetName()),
                  VerifiedCount > 0);
#else
    (void)Test;
    (void)Mat;
#endif
}

void VerifySkyAndFxMaterialsCompileCleanly(FAutomationTestBase& Test)
{
#if WITH_EDITOR
    static constexpr const TCHAR* SkyFxMaterialPaths[5] = {
        TEXT("/Game/Sky/M_Clouds.M_Clouds"),      TEXT("/Game/Sky/M_SkyDome.M_SkyDome"),
        TEXT("/Game/FX/M_FX_Rain.M_FX_Rain"),     TEXT("/Game/FX/M_FX_Snow.M_FX_Snow"),
        TEXT("/Game/FX/M_FX_Leaves.M_FX_Leaves"),
    };
    TArray<UMaterialInterface*> Mats;
    for (const TCHAR* ObjPath : SkyFxMaterialPaths)
    {
        UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, ObjPath);
        Test.TestNotNull(FString::Printf(TEXT("T-ENG-09 loaded %s"), ObjPath), Mat);
        if (Mat)
        {
            Mats.Add(Mat);
        }
    }

    FAssetCompilingManager::Get().FinishAllCompilation();

    for (UMaterialInterface* Mat : Mats)
    {
        UMaterial* BaseMat = Mat->GetMaterial();
        TSet<const UMaterialFunctionInterface*> Visited;
        const bool bHasTime = BaseMat && HasTimeNodeInExpressions(BaseMat->GetExpressions(), Visited);
        Test.TestFalse(FString::Printf(TEXT("T-ENG-09 %s forbids UMaterialExpressionTime"), *Mat->GetName()), bHasTime);
        VerifySingleSkyMaterialCompiled(Test, Mat);
    }
#else
    (void)Test;
#endif
}
#if WITH_EDITOR
bool HasSkyAtmosphereViewLuminanceExpression(TConstArrayView<TObjectPtr<UMaterialExpression>> Expressions,
                                             TSet<const UMaterialFunctionInterface*>& VisitedFunctions)
{
    for (const UMaterialExpression* Expr : Expressions)
    {
        if (!Expr)
        {
            continue;
        }
        if (Expr->IsA<UMaterialExpressionSkyAtmosphereViewLuminance>())
        {
            return true;
        }
        if (const UMaterialExpressionMaterialFunctionCall* FnCall =
                Cast<UMaterialExpressionMaterialFunctionCall>(Expr))
        {
            const UMaterialFunctionInterface* Func = FnCall->MaterialFunction;
            if (Func && !VisitedFunctions.Contains(Func))
            {
                VisitedFunctions.Add(Func);
                if (HasSkyAtmosphereViewLuminanceExpression(Func->GetExpressions(), VisitedFunctions))
                {
                    return true;
                }
            }
        }
    }
    return false;
}
#endif

struct FHomeValleySkyRuntimeHarness
{
    UWorld* World = nullptr;
    APlayerController* PlayerController = nullptr;
    AMurimCameraPawn* CameraPawn = nullptr;
    UMurimWorldSubsystem* WorldSubsystem = nullptr;
    AMurimSkyDirector* SkyDirector = nullptr;
    ALandscape* Landscape = nullptr;
    UMaterialParameterCollectionInstance* MpcInstance = nullptr;
};

void DestroyHomeValleySkyRuntimeHarness(FHomeValleySkyRuntimeHarness& Harness)
{
    if (Harness.World)
    {
        Harness.World->BeginTearingDown();
        Harness.World->EndPlay(EEndPlayReason::Quit);
        if (GEngine)
        {
            GEngine->DestroyWorldContext(Harness.World);
        }
        Harness.World->DestroyWorld(false);
        FlushRenderingCommands();
        CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS);
        Harness.World = nullptr;
    }
}

bool CreateHomeValleySkyRuntimeHarness(FAutomationTestBase& Test, const TCHAR* WorldName,
                                       FHomeValleySkyRuntimeHarness& OutHarness)
{
    UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, FName(WorldName));
    Test.TestNotNull(TEXT("T-ENG-16 created HomeValley sky test world"), World);
    if (!World || !GEngine)
    {
        return false;
    }

    FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
    WorldContext.SetCurrentWorld(World);
    OutHarness.World = World;

    World->InitializeActorsForPlay(FURL());
    if (AWorldSettings* WS = World->GetWorldSettings())
    {
        WS->NotifyBeginPlay();
        WS->NotifyMatchStarted();
    }
    World->BeginPlay();

    bool bStreamOk = false;
    ULevelStreamingDynamic* Streaming = ULevelStreamingDynamic::LoadLevelInstance(
        World, TEXT("/Game/Maps/HomeValley"), FVector::ZeroVector, FRotator::ZeroRotator, bStreamOk);
    Test.TestTrue(TEXT("T-ENG-16 LoadLevelInstance /Game/Maps/HomeValley succeeded"), bStreamOk && Streaming != nullptr);
    World->FlushLevelStreaming(EFlushLevelStreamingType::Full);
    if (!bStreamOk)
    {
        return false;
    }

    OutHarness.WorldSubsystem = World->GetSubsystem<UMurimWorldSubsystem>();
    Test.TestNotNull(TEXT("T-ENG-16 HomeValley world has UMurimWorldSubsystem"), OutHarness.WorldSubsystem);
    if (!OutHarness.WorldSubsystem)
    {
        return false;
    }
    OutHarness.WorldSubsystem->SetHold(Murim::EHold::Loading, false);
    OutHarness.WorldSubsystem->SetUserPausedForTest(false);

    for (TActorIterator<AMurimSkyDirector> It(World); It; ++It)
    {
        OutHarness.SkyDirector = *It;
        break;
    }
    Test.TestNotNull(TEXT("T-ENG-16 HomeValley contains AMurimSkyDirector"), OutHarness.SkyDirector);

    for (TActorIterator<ALandscape> It(World); It; ++It)
    {
        OutHarness.Landscape = *It;
        break;
    }
    Test.TestNotNull(TEXT("T-ENG-16 HomeValley contains ALandscape"), OutHarness.Landscape);

    FActorSpawnParameters SpawnParams;
    SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    OutHarness.PlayerController = World->SpawnActor<APlayerController>(SpawnParams);
    OutHarness.CameraPawn = World->SpawnActor<AMurimCameraPawn>(SpawnParams);
    Test.TestNotNull(TEXT("T-ENG-16 spawned APlayerController"), OutHarness.PlayerController);
    Test.TestNotNull(TEXT("T-ENG-16 spawned AMurimCameraPawn"), OutHarness.CameraPawn);
    if (!OutHarness.SkyDirector || !OutHarness.Landscape || !OutHarness.PlayerController || !OutHarness.CameraPawn)
    {
        return false;
    }

    OutHarness.PlayerController->Possess(OutHarness.CameraPawn);
    OutHarness.CameraPawn->InitializeRigConfig(OutHarness.WorldSubsystem->GetCameraConfig());
    OutHarness.CameraPawn->SetPose(FVector2D(-22000.0, 0.0), 0.0, 4000.0, 0.0);
    OutHarness.CameraPawn->InitializeFocusZFromGround();

    UMaterialParameterCollection* Mpc =
        LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/World/MPC_World.MPC_World"));
    Test.TestNotNull(TEXT("T-ENG-16 loaded /Game/World/MPC_World"), Mpc);
    if (Mpc)
    {
        OutHarness.MpcInstance = World->GetParameterCollectionInstance(Mpc);
    }
    Test.TestNotNull(TEXT("T-ENG-16 resolved MPC_World instance"), OutHarness.MpcInstance);

    return OutHarness.MpcInstance != nullptr;
}

bool VerifyRealHomeValleySkyBindingsAndBehavior(FAutomationTestBase& Test, FHomeValleySkyRuntimeHarness& Harness,
                                                const TCHAR* Prefix)
{
    AMurimSkyDirector* Director = Harness.SkyDirector;
    Test.TestNotNull(FString::Printf(TEXT("%s SunLight bound"), Prefix), Director->SunLight.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s MoonLight bound"), Prefix), Director->MoonLight.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s SkyAtmosphere bound"), Prefix), Director->SkyAtmosphere.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s SkyLight bound"), Prefix), Director->SkyLight.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s VolumetricCloud bound"), Prefix), Director->VolumetricCloud.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s HeightFog bound"), Prefix), Director->HeightFog.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s PostProcessVolume bound"), Prefix), Director->PostProcessVolume.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s SkyDomeActor bound"), Prefix), Director->SkyDomeActor.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s RainSystem bound"), Prefix), Director->RainSystem.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s SnowSystem bound"), Prefix), Director->SnowSystem.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s LeavesSystem bound"), Prefix), Director->LeavesSystem.Get());
    Test.TestNotNull(FString::Printf(TEXT("%s RainComponent created"), Prefix), Director->GetRainComponent());
    Test.TestNotNull(FString::Printf(TEXT("%s SnowComponent created"), Prefix), Director->GetSnowComponent());
    Test.TestNotNull(FString::Printf(TEXT("%s LeavesComponent created"), Prefix), Director->GetLeavesComponent());

    if (!Director->SunLight || !Director->MoonLight || !Director->HeightFog)
    {
        return false;
    }

    struct FPhaseProbe
    {
        const TCHAR* Name;
        int32 TickOfDay;
        bool bExpectDaySun;
    };
    const FPhaseProbe PhaseProbes[4] = {
        {TEXT("Dawn"), 1000, true},
        {TEXT("Day"), 6000, true},
        {TEXT("Dusk"), 15000, false},
        {TEXT("Night"), 20000, false},
    };
    const Murim::EWeather Weathers[5] = {
        Murim::EWeather::Clear, Murim::EWeather::Overcast, Murim::EWeather::Rain, Murim::EWeather::Mist,
        Murim::EWeather::Snow,
    };

    for (const FPhaseProbe& Phase : PhaseProbes)
    {
        for (Murim::EWeather Weather : Weathers)
        {
            const Murim::ESeason Season =
                (Weather == Murim::EWeather::Snow) ? Murim::ESeason::Winter : Murim::ESeason::Spring;
            const int32 WetPpm = (Weather == Murim::EWeather::Rain) ? 1000000 : 0;
            const int32 SnowPpm = (Weather == Murim::EWeather::Snow) ? 1000000 : 0;
            Test.TestTrue(FString::Printf(TEXT("%s %s/%d SetDeterministicWorldState succeeded"), Prefix, Phase.Name,
                                          int32(Weather)),
                          Harness.WorldSubsystem->SetDeterministicWorldState(
                              {1, Season, 1, Phase.TickOfDay, Weather, WetPpm, SnowPpm, true, true}));
            Test.TestTrue(FString::Printf(TEXT("%s %s/%d applied requested weather"), Prefix, Phase.Name,
                                          int32(Weather)),
                          Harness.WorldSubsystem->GetWeather().Current == Weather);
            Director->ApplyCurrentSkyState();
            Harness.World->Tick(LEVELTICK_All, 0.016f);

            const FMurimSkyState& SkyState = Director->GetLastSkyState();
            const UDirectionalLightComponent* SunComp =
                Director->SunLight ? Cast<UDirectionalLightComponent>(Director->SunLight->GetLightComponent()) : nullptr;
            const UDirectionalLightComponent* MoonComp =
                Director->MoonLight ? Cast<UDirectionalLightComponent>(Director->MoonLight->GetLightComponent())
                                    : nullptr;
            Test.TestNotNull(TEXT("Sun light component valid"), SunComp);
            Test.TestNotNull(TEXT("Moon light component valid"), MoonComp);
            if (SunComp && MoonComp)
            {
                if (Phase.TickOfDay == 6000)
                {
                    Test.TestTrue(FString::Printf(TEXT("%s Day/%d Sun active > Moon"), Prefix, int32(Weather)),
                                  SunComp->Intensity > 0.0f && FMath::IsNearlyZero(MoonComp->Intensity, 1e-3f));
                }
                else if (Phase.TickOfDay == 20000)
                {
                    Test.TestTrue(FString::Printf(TEXT("%s Night/%d Moon active & Sun zero"), Prefix, int32(Weather)),
                                  FMath::IsNearlyZero(SunComp->Intensity, 1e-3f) && MoonComp->Intensity > 0.0f);
                }
            }

            if (const UExponentialHeightFogComponent* FogComp = Director->HeightFog->GetComponent())
            {
                Test.TestTrue(FString::Printf(TEXT("%s %s/%d HeightFog finite & positive"), Prefix, Phase.Name,
                                              int32(Weather)),
                              FMath::IsFinite(FogComp->FogDensity) && FogComp->FogDensity > 0.0f &&
                                  FogComp->FogDensity <= 0.1f);
            }
            Test.TestTrue(FString::Printf(TEXT("%s %s/%d NightAmount in [0,1]"), Prefix, Phase.Name, int32(Weather)),
                          SkyState.NightAmount >= 0.0f && SkyState.NightAmount <= 1.0f);
            Test.TestTrue(FString::Printf(TEXT("%s %s/%d CloudFair in [0,1]"), Prefix, Phase.Name, int32(Weather)),
                          SkyState.CloudFair >= 0.0f && SkyState.CloudFair <= 1.0f);
        }
    }

    // Verify Rain increases primary fog density and Mist increases secondary fog density + MistAmount vs Clear at Day.
    Harness.WorldSubsystem->SetDeterministicWorldState(
        {1, Murim::ESeason::Spring, 1, 6000, Murim::EWeather::Clear, 0, 0, true, true});
    Director->ApplyCurrentSkyState();
    const UExponentialHeightFogComponent* FogComp = Director->HeightFog->GetComponent();
    const float ClearFog = FogComp->FogDensity;
    const float ClearSecondFog = FogComp->SecondFogData.FogDensity;

    Harness.WorldSubsystem->SetDeterministicWorldState(
        {1, Murim::ESeason::Spring, 1, 6000, Murim::EWeather::Rain, 0, 0, true, true});
    Director->ApplyCurrentSkyState();
    const float RainFog = FogComp->FogDensity;
    Test.TestTrue(FString::Printf(TEXT("%s Rain primary fog (%f) > Clear fog (%f)"), Prefix, RainFog, ClearFog),
                  RainFog > ClearFog + 0.005f);

    Harness.WorldSubsystem->SetDeterministicWorldState(
        {1, Murim::ESeason::Spring, 1, 6000, Murim::EWeather::Mist, 0, 0, true, true});
    Director->ApplyCurrentSkyState();
    const float MistSecondFog = FogComp->SecondFogData.FogDensity;
    const FMurimSkyState MistState = Director->GetLastSkyState();
    Test.TestTrue(FString::Printf(TEXT("%s Mist secondary fog (%f) > Clear (%f) and MistAmount (%f) > 0.99"),
                                  Prefix, MistSecondFog, ClearSecondFog, MistState.MistAmount),
                  MistSecondFog > ClearSecondFog + 0.04f && MistState.MistAmount > 0.99f);

    return true;
}

bool TryFindForestAndMeadowPoints(UTexture2D* MaskTex, const ALandscape* Landscape, FVector2D& OutForestXY,
                                  FVector2D& OutMeadowXY)
{
#if WITH_EDITORONLY_DATA
    if (!MaskTex || !Landscape)
    {
        return false;
    }

    TArray64<uint8> MipData;
    if (!MaskTex->Source.IsValid() || !MaskTex->Source.GetMipData(MipData, 0))
    {
        return false;
    }

    const int32 SizeX = MaskTex->Source.GetSizeX();
    const int32 SizeY = MaskTex->Source.GetSizeY();
    const ETextureSourceFormat Format = MaskTex->Source.GetFormat();
    if (SizeX < 8 || SizeY < 8)
    {
        return false;
    }

    auto SampleMask01 = [&](int32 X, int32 Y) -> float
    {
        const int64 Idx = int64(Y) * SizeX + X;
        if (Format == TSF_G8)
        {
            return (Idx < MipData.Num()) ? (float(MipData[Idx]) / 255.0f) : 0.0f;
        }
        if (Format == TSF_BGRA8)
        {
            const int64 ByteIdx = Idx * 4;
            return (ByteIdx + 3 < MipData.Num()) ? (float(MipData[ByteIdx + 2]) / 255.0f) : 0.0f;
        }
        if (Format == TSF_G16)
        {
            const int64 ByteIdx = Idx * 2;
            if (ByteIdx + 1 < MipData.Num())
            {
                const uint16 Val = uint16(MipData[ByteIdx]) | (uint16(MipData[ByteIdx + 1]) << 8);
                return float(Val) / 65535.0f;
            }
        }
        return 0.0f;
    };

    const FTransform LandTf = Landscape->GetActorTransform();
    bool bFoundForest = false;
    bool bFoundMeadow = false;
    const int32 Margin = FMath::Max(2, SizeX / 32);
    for (int32 Y = Margin; Y < SizeY - Margin && (!bFoundForest || !bFoundMeadow); ++Y)
    {
        for (int32 X = Margin; X < SizeX - Margin && (!bFoundForest || !bFoundMeadow); ++X)
        {
            float MinNeighbor = 1.0f;
            float MaxNeighbor = 0.0f;
            for (int32 Dy = -2; Dy <= 2; ++Dy)
            {
                for (int32 Dx = -2; Dx <= 2; ++Dx)
                {
                    const float V = SampleMask01(X + Dx, Y + Dy);
                    MinNeighbor = FMath::Min(MinNeighbor, V);
                    MaxNeighbor = FMath::Max(MaxNeighbor, V);
                }
            }
            const double LocalX = (double(X) + 0.5) * (4032.0 / double(SizeX));
            const double LocalY = (double(Y) + 0.5) * (4032.0 / double(SizeY));
            const FVector WorldPt = LandTf.TransformPosition(FVector(LocalX, LocalY, 0.0));
            const FVector2D WorldXY(WorldPt.X, WorldPt.Y);
            if (FMath::Abs(WorldXY.X) > 70000.0 || FMath::Abs(WorldXY.Y) > 60000.0)
            {
                continue;
            }
            if (!bFoundForest && MinNeighbor >= 0.85f)
            {
                OutForestXY = WorldXY;
                bFoundForest = true;
            }
            if (!bFoundMeadow && MaxNeighbor <= 0.02f)
            {
                OutMeadowXY = WorldXY;
                bFoundMeadow = true;
            }
        }
    }
    return bFoundForest && bFoundMeadow;
#else
    (void)MaskTex;
    (void)Landscape;
    (void)OutForestXY;
    (void)OutMeadowXY;
    return false;
#endif
}
} // namespace

// T-ENG-09: AMurimSkyDirector sun/moon vectors, horizon fade, moods, weather targets, star/moon visibility,
// Niagara/CloudTime pause & speed, and real HomeValley sky/fog bindings & runtime state sweep.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameSkyDirectorTest, "Murim.Game.Sky.T_ENG_09_SkyDirector", SkyTestFlags)

bool FMurimGameSkyDirectorTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    FMurimSkyTestHarness Harness;
    ON_SCOPE_EXIT
    {
        if (Harness.World)
        {
            Harness.World->DestroyWorld(false);
            Harness.World = nullptr;
        }
    };

    if (!CreateSkyTestHarness(*this, Harness))
    {
        return false;
    }

    VerifyCelestialDirections(*this, Harness);
    VerifyExclusivityHorizonFadeAndMoonLux(*this, Harness);
    VerifyMoodKeysAndSeasonBlend(*this, Harness);
    VerifyWeatherTargetsTransitionsAndNightVisibility(*this, Harness);
    VerifyPauseAndFastestNiagaraAndCloudTime(*this, Harness);
    VerifySkyAndFxMaterialsCompileCleanly(*this);

    FHomeValleySkyRuntimeHarness HomeHarness;
    ON_SCOPE_EXIT
    {
        DestroyHomeValleySkyRuntimeHarness(HomeHarness);
    };
    if (CreateHomeValleySkyRuntimeHarness(*this, TEXT("T_ENG_09_HomeValleySkyWorld"), HomeHarness))
    {
        VerifyRealHomeValleySkyBindingsAndBehavior(*this, HomeHarness, TEXT("T-ENG-09 HomeValley"));
    }

    return true;
}

// T-ENG-16: Real HomeValley sky/fog pre-BeginPlay density, SkyDome Night Clear capture, and NS_Leaves forest mask
// binding & runtime emission check.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameHomeValleySkyAndNiagaraTest,
                                 "Murim.Game.Sky.T_ENG_16_HomeValleySkyAndNiagara", SkyTestFlags)

bool FMurimGameHomeValleySkyAndNiagaraTest::RunTest(const FString& Parameters)
{
    (void)Parameters;

    // 1. Inspect serialized ExponentialHeightFog FogDensity (<= 0.001) prior to BeginPlay().
    UPackage* MapPkg = LoadPackage(nullptr, TEXT("/Game/Maps/HomeValley"), LOAD_None);
    TestNotNull(TEXT("T-ENG-16 loaded /Game/Maps/HomeValley package"), MapPkg);
    UWorld* SerializedWorld = MapPkg ? UWorld::FindWorldInPackage(MapPkg) : nullptr;
    TestNotNull(TEXT("T-ENG-16 found UWorld in HomeValley package"), SerializedWorld);
    if (!SerializedWorld || !SerializedWorld->PersistentLevel)
    {
        return false;
    }

    int32 SerializedFogCount = 0;
    for (AActor* Actor : SerializedWorld->PersistentLevel->Actors)
    {
        if (const AExponentialHeightFog* FogActor = Cast<AExponentialHeightFog>(Actor))
        {
            if (const UExponentialHeightFogComponent* FogComp = FogActor->GetComponent())
            {
                ++SerializedFogCount;
                TestTrue(FString::Printf(TEXT("T-ENG-16 pre-BeginPlay ExponentialHeightFog density (%f) <= 0.001"),
                                          FogComp->FogDensity),
                         FogComp->FogDensity <= 0.001f);
            }
        }
    }
    TestTrue(TEXT("T-ENG-16 serialized HomeValley contains ExponentialHeightFog"), SerializedFogCount >= 1);

    // 2. Stream HomeValley into a runtime Game world with BeginPlay() executed.
    FHomeValleySkyRuntimeHarness Harness;
    ON_SCOPE_EXIT
    {
        DestroyHomeValleySkyRuntimeHarness(Harness);
    };
    if (!CreateHomeValleySkyRuntimeHarness(*this, TEXT("T_ENG_16_HomeValleySkyRuntimeWorld"), Harness))
    {
        return false;
    }

    VerifyRealHomeValleySkyBindingsAndBehavior(*this, Harness, TEXT("T-ENG-16"));

    // 3. Verify M_SkyDome bIsSky == true and uses UMaterialExpressionSkyAtmosphereViewLuminance.
    const UStaticMeshComponent* SkyDomeMesh =
        Harness.SkyDirector->SkyDomeActor
            ? Harness.SkyDirector->SkyDomeActor->FindComponentByClass<UStaticMeshComponent>()
            : nullptr;
    TestNotNull(TEXT("T-ENG-16 SkyDomeActor has StaticMeshComponent"), SkyDomeMesh);
    UMaterialInterface* SkyDomeMatIf = SkyDomeMesh ? SkyDomeMesh->GetMaterial(0) : nullptr;
    UMaterial* SkyDomeMat = SkyDomeMatIf ? SkyDomeMatIf->GetMaterial() : nullptr;
    TestNotNull(TEXT("T-ENG-16 SkyDome material resolved"), SkyDomeMat);
    if (SkyDomeMat)
    {
        TestTrue(TEXT("T-ENG-16 M_SkyDome bIsSky == true"), SkyDomeMat->bIsSky != 0);
#if WITH_EDITOR
        TSet<const UMaterialFunctionInterface*> VisitedFuncs;
        TestTrue(TEXT("T-ENG-16 M_SkyDome uses UMaterialExpressionSkyAtmosphereViewLuminance"),
                 HasSkyAtmosphereViewLuminanceExpression(SkyDomeMat->GetExpressions(), VisitedFuncs));
#endif
    }

    // 4. Night Clear SkyDome capture: NightAmount * CloudFair == 1.0 and zero warning-glyph pixels.
    Harness.WorldSubsystem->SetDeterministicWorldState(
        {1, Murim::ESeason::Spring, 1, 20000, Murim::EWeather::Clear, 0, 0, true, true});
    Harness.SkyDirector->ApplyCurrentSkyState();
    Harness.World->Tick(LEVELTICK_All, 0.016f);

    float MpcNightAmount = 0.0f;
    float MpcCloudFair = 0.0f;
    TestTrue(TEXT("T-ENG-16 MPC NightAmount parameter exists"),
             Harness.MpcInstance->GetScalarParameterValue(TEXT("NightAmount"), MpcNightAmount));
    TestTrue(TEXT("T-ENG-16 MPC CloudFair parameter exists"),
             Harness.MpcInstance->GetScalarParameterValue(TEXT("CloudFair"), MpcCloudFair));
    TestEqual(TEXT("T-ENG-16 Night Clear NightAmount * CloudFair == 1.0"), MpcNightAmount * MpcCloudFair, 1.0f, 1e-3f);

    UTextureRenderTarget2D* SkyRT = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
    SkyRT->RenderTargetFormat = RTF_RGBA8;
    SkyRT->InitAutoFormat(128, 128);
    SkyRT->UpdateResourceImmediate(true);

    FActorSpawnParameters CaptureSpawn;
    CaptureSpawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    ASceneCapture2D* SkyCapture = Harness.World->SpawnActor<ASceneCapture2D>(
        FVector(0.0, 0.0, 5000.0), FRotator(70.0, 0.0, 0.0), CaptureSpawn);
    TestNotNull(TEXT("T-ENG-16 spawned Night Clear SkyDome SceneCapture2D"), SkyCapture);
    if (SkyCapture && SkyCapture->GetCaptureComponent2D())
    {
        USceneCaptureComponent2D* Cap = SkyCapture->GetCaptureComponent2D();
        Cap->TextureTarget = SkyRT;
        Cap->CaptureSource = SCS_FinalColorLDR;
        Cap->bCaptureEveryFrame = false;
        Cap->bCaptureOnMovement = false;
        Cap->FOVAngle = 90.0f;
        Cap->CaptureScene();
        FlushRenderingCommands();

        TArray<FColor> Pixels;
        if (FTextureRenderTargetResource* RTRes = SkyRT->GameThread_GetRenderTargetResource())
        {
            RTRes->ReadPixels(Pixels);
        }
        TestEqual(TEXT("T-ENG-16 Night Clear SkyDome read 128x128 pixels"), Pixels.Num(), 128 * 128);

        int32 WarningGlyphPixels = 0;
        double SumLuma = 0.0;
        for (const FColor& Px : Pixels)
        {
            const bool bMagenta = (Px.R > 190 && Px.G < 60 && Px.B > 190);
            const bool bYellowWarn = (Px.R > 200 && Px.G > 160 && Px.B < 60);
            const bool bRedWarn = (Px.R > 210 && Px.G < 50 && Px.B < 50);
            if (bMagenta || bYellowWarn || bRedWarn)
            {
                ++WarningGlyphPixels;
            }
            SumLuma += (0.2126 * Px.R + 0.7152 * Px.G + 0.0722 * Px.B) / 255.0;
        }
        const double MeanLuma = Pixels.Num() > 0 ? (SumLuma / double(Pixels.Num())) : 1.0;
        TestEqual(TEXT("T-ENG-16 Night Clear SkyDome capture has zero warning-glyph pixels"), WarningGlyphPixels, 0);
        TestTrue(FString::Printf(TEXT("T-ENG-16 Night Clear SkyDome mean luminance (%f) < 0.35"), MeanLuma),
                 MeanLuma < 0.35);
    }

    // 5. NS_Leaves inspection: T_HomeValley_Layer_ForestFloor binding and 0.5 threshold.
    UNiagaraSystem* LeavesSys = Harness.SkyDirector->LeavesSystem.Get();
    UNiagaraComponent* LeavesComp = Harness.SkyDirector->GetLeavesComponent();
    UTexture2D* ForestMaskTex = nullptr;
    bool bFoundForestMaskDI = false;
    bool bFoundHalfThreshold = false;
    bool bLeavesCpuSim = false;

    if (LeavesSys)
    {
        for (const FNiagaraEmitterHandle& Handle : LeavesSys->GetEmitterHandles())
        {
            const FVersionedNiagaraEmitterData* EmitterData = Handle.GetEmitterData();
            if (!EmitterData)
            {
                continue;
            }
            if (EmitterData->SimTarget == ENiagaraSimTarget::CPUSim)
            {
                bLeavesCpuSim = true;
            }
            EmitterData->ForEachScript(
                [&](UNiagaraScript* Script)
                {
                    if (!Script)
                    {
                        return;
                    }
#if WITH_EDITORONLY_DATA
                    for (const FNiagaraScriptDataInterfaceInfo& DIInfo : Script->GetCachedDefaultDataInterfaces())
                    {
                        if (const UNiagaraDataInterfaceTexture* TexDI =
                                Cast<UNiagaraDataInterfaceTexture>(DIInfo.DataInterface))
                        {
                            UTexture* BoundTex = TexDI->Texture.Get();
                            if (!BoundTex && LeavesComp && TexDI->TextureUserParameter.Parameter.IsValid())
                            {
                                BoundTex = Cast<UTexture>(LeavesComp->GetOverrideParameters().GetUObject(
                                    TexDI->TextureUserParameter.Parameter));
                            }
                            if (BoundTex && BoundTex->GetName().Contains(TEXT("T_HomeValley_Layer_ForestFloor")))
                            {
                                bFoundForestMaskDI = true;
                                ForestMaskTex = Cast<UTexture2D>(BoundTex);
                            }
                        }
                    }
#endif

                    TArray<FNiagaraVariable> RapidVars;
                    Script->RapidIterationParameters.GetParameters(RapidVars);
                    for (const FNiagaraVariable& Var : RapidVars)
                    {
                        if (Var.GetType() == FNiagaraTypeDefinition::GetFloatDef())
                        {
                            float Val = 0.0f;
                            Script->RapidIterationParameters.GetParameterValue(Val, Var);
                            if (FMath::IsNearlyEqual(Val, 0.5f, 1e-4f))
                            {
                                bFoundHalfThreshold = true;
                            }
                        }
                    }
                });
        }
    }

    TestTrue(TEXT("T-ENG-16 NS_Leaves binds T_HomeValley_Layer_ForestFloor"), bFoundForestMaskDI);
    TestTrue(TEXT("T-ENG-16 NS_Leaves has 0.5 forest mask threshold"), bFoundHalfThreshold);
    TestNotNull(TEXT("T-ENG-16 resolved T_HomeValley_Layer_ForestFloor UTexture2D"), ForestMaskTex);

    // 6. User.FocusPoint / User.LeafDiscRadius updates & Autumn forest vs meadow emission/visibility.
    FVector2D ForestXY(-22000.0, 0.0);
    FVector2D MeadowXY(-22000.0, 0.0);
    const bool bFoundSamplePoints =
        TryFindForestAndMeadowPoints(ForestMaskTex, Harness.Landscape, ForestXY, MeadowXY);
    TestTrue(TEXT("T-ENG-16 located forest (>0.85) and meadow (<0.02) points on T_HomeValley_Layer_ForestFloor"),
             bFoundSamplePoints);

    if (bFoundSamplePoints && LeavesComp)
    {
        auto ReadFocusAndRadius = [&](FVector& OutFocus, float& OutRadius) -> bool
        {
            const FNiagaraParameterStore* ActiveParams = &LeavesComp->GetOverrideParameters();
            if (const FNiagaraSystemInstanceControllerConstPtr Controller =
                    LeavesComp->GetSystemInstanceController())
            {
                if (const FNiagaraSystemInstance* SysInst = Controller->GetSystemInstance_Unsafe())
                {
                    if (const FNiagaraUserRedirectionParameterStore* SysParams = SysInst->GetOverrideParameters())
                    {
                        ActiveParams = SysParams;
                    }
                }
            }

            const FNiagaraParameterStore& Params = *ActiveParams;
            bool bGotFocus = false;
            if (const FVector* PosVal = Params.GetPositionParameterValue(TEXT("User.FocusPoint")))
            {
                OutFocus = *PosVal;
                bGotFocus = true;
            }
            else
            {
                const FNiagaraVariableBase VecVar(FNiagaraTypeDefinition::GetVec3Def(), TEXT("User.FocusPoint"));
                FVector3f VecVal = FVector3f::ZeroVector;
                if (Params.IndexOf(VecVar) != INDEX_NONE)
                {
                    Params.GetParameterValue(VecVal, VecVar);
                    OutFocus = FVector(VecVal);
                    bGotFocus = true;
                }
            }

            const FNiagaraVariableBase RadiusVar(FNiagaraTypeDefinition::GetFloatDef(), TEXT("User.LeafDiscRadius"));
            const bool bGotRadius = Params.IndexOf(RadiusVar) != INDEX_NONE;
            if (bGotRadius)
            {
                Params.GetParameterValue(OutRadius, RadiusVar);
            }
            return bGotFocus && bGotRadius;
        };

        auto CountEmitterParticles = [&]() -> int32
        {
            int32 Total = 0;
            if (const FNiagaraSystemInstanceControllerConstPtr Controller =
                    LeavesComp->GetSystemInstanceController())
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
        };

        auto CaptureLeafCoverage = [&](const FVector& FocusCenter) -> int32
        {
            UTextureRenderTarget2D* LeafRT = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
            LeafRT->RenderTargetFormat = RTF_RGBA16f;
            LeafRT->InitAutoFormat(1024, 1024);
            LeafRT->UpdateResourceImmediate(true);

            // Frame the 3,000 cm leaf spawn disc (500..2,000 cm above FocusCenter) at >= 2 px per 12 cm leaf.
            ASceneCapture2D* LeafCapActor = Harness.World->SpawnActor<ASceneCapture2D>(
                FocusCenter + FVector(0.0, 0.0, 3500.0), FRotator(-90.0, 0.0, 0.0), CaptureSpawn);
            int32 NonZeroLeafPixels = 0;
            if (LeafCapActor && LeafCapActor->GetCaptureComponent2D())
            {
                USceneCaptureComponent2D* Cap = LeafCapActor->GetCaptureComponent2D();
                Cap->TextureTarget = LeafRT;
                Cap->CaptureSource = SCS_SceneColorHDR;
                Cap->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
                Cap->ShowOnlyComponent(LeavesComp);
                Cap->ShowFlags.SetAtmosphere(false);
                Cap->ShowFlags.SetFog(false);
                Cap->ShowFlags.SetPostProcessing(false);
                Cap->ShowFlags.SetEyeAdaptation(false);
                Cap->bCaptureEveryFrame = false;
                Cap->bCaptureOnMovement = false;
                Cap->FOVAngle = 90.0f;
                // First capture dispatches GPUComputeSim Niagara stages on the render thread; second captures simulated sprites.
                Cap->CaptureScene();
                FlushRenderingCommands();
                Cap->CaptureScene();
                FlushRenderingCommands();

                TArray<FFloat16Color> LinearPixels;
                if (FTextureRenderTargetResource* RTRes = LeafRT->GameThread_GetRenderTargetResource())
                {
                    RTRes->ReadFloat16Pixels(LinearPixels);
                }
                for (const FFloat16Color& Px : LinearPixels)
                {
                    if (Px.R.GetFloat() > 1e-3f || Px.G.GetFloat() > 1e-3f || Px.B.GetFloat() > 1e-3f)
                    {
                        ++NonZeroLeafPixels;
                    }
                }
                LeafCapActor->Destroy();
            }
            return NonZeroLeafPixels;
        };

        // Switch to Autumn Clear Day (Day 3 of 6-day season) and move focus over forest floor.
        TestTrue(TEXT("T-ENG-16 SetDeterministicWorldState Autumn Day 3 succeeded"),
                 Harness.WorldSubsystem->SetDeterministicWorldState(
                     {1, Murim::ESeason::Autumn, 3, 6000, Murim::EWeather::Clear, 0, 0, false, true}));
        Harness.WorldSubsystem->SetHold(Murim::EHold::Loading, false);
        Harness.WorldSubsystem->SetUserPausedForTest(false);
        Harness.CameraPawn->SetPose(ForestXY, 0.0, 4000.0, 0.0);
        Harness.CameraPawn->InitializeFocusZFromGround();
#if WITH_EDITOR
        if (UMaterial* LeafMat = LoadObject<UMaterial>(nullptr, TEXT("/Game/FX/M_FX_Leaves.M_FX_Leaves")))
        {
            if (FMaterialResource* LeafMatRes = LeafMat->GetMaterialResource(GMaxRHIShaderPlatform))
            {
                LeafMatRes->FinishCompilation();
            }
        }
#endif
        FlushRenderingCommands();
#if WITH_EDITOR
        if (UNiagaraSystem* LeavesAsset = LeavesComp->GetAsset())
        {
            LeavesAsset->RequestCompile(true);
            LeavesAsset->WaitForCompilationComplete(true, true);
        }
#endif
        ++GFrameCounter;
        Harness.World->Tick(LEVELTICK_All, 0.05f);
        LeavesComp->MarkRenderStateDirty();
        LeavesComp->ReinitializeSystem();
        for (int32 Step = 0; Step < 40; ++Step)
        {
            ++GFrameCounter;
            Harness.World->Tick(LEVELTICK_All, 0.05f);
        }

        FVector ForestFocusParam = FVector::ZeroVector;
        float ForestDiscRadius = 0.0f;
        const bool bReadForest = ReadFocusAndRadius(ForestFocusParam, ForestDiscRadius);
        TestTrue(TEXT("T-ENG-16 NS_Leaves User.FocusPoint & User.LeafDiscRadius bound at forest"),
                 bReadForest);
        TestTrue(FString::Printf(TEXT("T-ENG-16 User.FocusPoint (%f, %f) matches forest (%f, %f)"), ForestFocusParam.X,
                                 ForestFocusParam.Y, ForestXY.X, ForestXY.Y),
                 FVector2D::Distance(FVector2D(ForestFocusParam.X, ForestFocusParam.Y), ForestXY) < 250.0);
        TestTrue(FString::Printf(TEXT("T-ENG-16 User.LeafDiscRadius (%f) > 0"), ForestDiscRadius),
                 ForestDiscRadius > 0.0f);

        const int32 ForestParticles = CountEmitterParticles();
        const int32 ForestLeafPixels = CaptureLeafCoverage(Harness.CameraPawn->GetRig().GetFocusPoint());
        if (bLeavesCpuSim)
        {
            TestTrue(FString::Printf(TEXT("T-ENG-16 Autumn forest leaf particle count (%d) > 0"), ForestParticles),
                     ForestParticles > 0);
        }
        TestTrue(FString::Printf(TEXT("T-ENG-16 Autumn forest leaves visible (%d particles, %d capture px)"),
                                 ForestParticles, ForestLeafPixels),
                 ForestLeafPixels > 0);

        // Move focus to open meadow, let SkyDirector sync User.FocusPoint, clear & re-simulate, verify 0 leaves.
        Harness.CameraPawn->SetPose(MeadowXY, 0.0, 4000.0, 0.0);
        Harness.CameraPawn->InitializeFocusZFromGround();
        ++GFrameCounter;
        Harness.World->Tick(LEVELTICK_All, 0.05f);
        LeavesComp->ReinitializeSystem();
        for (int32 Step = 0; Step < 40; ++Step)
        {
            ++GFrameCounter;
            Harness.World->Tick(LEVELTICK_All, 0.05f);
        }

        FVector MeadowFocusParam = FVector::ZeroVector;
        float MeadowDiscRadius = 0.0f;
        TestTrue(TEXT("T-ENG-16 NS_Leaves User.FocusPoint & User.LeafDiscRadius updated at meadow"),
                 ReadFocusAndRadius(MeadowFocusParam, MeadowDiscRadius));
        TestTrue(FString::Printf(TEXT("T-ENG-16 User.FocusPoint (%f, %f) moved to meadow (%f, %f)"),
                                 MeadowFocusParam.X, MeadowFocusParam.Y, MeadowXY.X, MeadowXY.Y),
                 FVector2D::Distance(FVector2D(MeadowFocusParam.X, MeadowFocusParam.Y), MeadowXY) < 250.0);

        const int32 MeadowParticles = CountEmitterParticles();
        const int32 MeadowLeafPixels = CaptureLeafCoverage(Harness.CameraPawn->GetRig().GetFocusPoint());
        if (bLeavesCpuSim)
        {
            TestEqual(TEXT("T-ENG-16 Autumn open meadow emits 0 active CPU leaves"), MeadowParticles, 0);
        }
        TestEqual(TEXT("T-ENG-16 Autumn open meadow renders 0 leaf pixels"), MeadowLeafPixels, 0);
    }

    return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
