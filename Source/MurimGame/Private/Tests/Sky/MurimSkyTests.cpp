#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#include "Misc/ScopeExit.h"
#include "NiagaraComponent.h"
#include "Sim/MurimSimTypes.h"
#include "Sky/MurimSkyDirector.h"
#include "World/MurimWorldConfigs.h"
#include "World/MurimWorldSubsystem.h"

#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "MaterialShared.h"
#include "Materials/Material.h"
#include "Materials/MaterialExpression.h"
#include "Materials/MaterialExpressionMaterialFunctionCall.h"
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
} // namespace

// T-ENG-09: AMurimSkyDirector sun/moon vectors, horizon fade, moods, weather targets, star/moon visibility, and
// Niagara/CloudTime pause & speed.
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

    return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
