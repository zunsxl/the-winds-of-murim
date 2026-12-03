#include "Containers/Ticker.h"
#include "Engine/World.h"
#include "HAL/CriticalSection.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/AutomationTest.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/OutputDevice.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Misc/ScopeExit.h"
#include "Misc/ScopeLock.h"
#include "MurimGameModule.h"
#include "Sim/MurimSimConfigs.h"
#include "Sim/MurimSimTypes.h"
#include "World/MurimConfigLoader.h"
#include "World/MurimWorldConfigs.h"
#include "World/MurimWorldSubsystem.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace
{
constexpr EAutomationTestFlags WorldTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter;

struct FMurimCapturedWarning
{
    FString Message;
};

class FMurimWarningCapture final : public FOutputDevice
{
public:
    virtual bool CanBeUsedOnAnyThread() const override
    {
        return true;
    }

    virtual bool CanBeUsedOnMultipleThreads() const override
    {
        return true;
    }

    virtual void Serialize(const TCHAR* V, ELogVerbosity::Type Verbosity, const FName& Category) override
    {
        if (Verbosity == ELogVerbosity::Warning && Category == LogMurim.GetCategoryName())
        {
            FScopeLock Lock(&Mutex);
            Warnings.Add(FMurimCapturedWarning{FString(V)});
        }
    }

    void Reset()
    {
        FScopeLock Lock(&Mutex);
        Warnings.Reset();
    }

    TArray<FMurimCapturedWarning> GetWarningsSnapshot() const
    {
        FScopeLock Lock(&Mutex);
        return Warnings;
    }

private:
    mutable FCriticalSection Mutex;
    TArray<FMurimCapturedWarning> Warnings;
};

FString MakeValidClockJson(int32 OrdinaryTicks = 200, int32 DaysPerSeason = 8)
{
    return FString::Printf(TEXT("{\n"
                                "  \"schemaVersion\": 1,\n"
                                "  \"ordinaryTicksPerSecond\": %d,\n"
                                "  \"speedMultipliers\": [2, 4, 16],\n"
                                "  \"daysPerSeason\": %d,\n"
                                "  \"startTickOfDay\": 3000,\n"
                                "  \"seasonBlendTicks\": 40000,\n"
                                "  \"leafRampTicks\": 16000,\n"
                                "  \"maxRealDeltaSeconds\": 0.5\n"
                                "}\n"),
                           OrdinaryTicks, DaysPerSeason);
}

FString MakeValidWeatherJson(int32 MinSpellTicks = 9000, int32 WetGain = 6000)
{
    return FString::Printf(TEXT("{\n"
                                "  \"schemaVersion\": 1,\n"
                                "  \"spellsPerSeason\": 8,\n"
                                "  \"bagSpring\": [3, 1, 2, 2, 0],\n"
                                "  \"bagSummer\": [4, 1, 2, 1, 0],\n"
                                "  \"bagAutumn\": [3, 2, 1, 2, 0],\n"
                                "  \"bagWinter\": [2, 2, 1, 1, 2],\n"
                                "  \"minSpellTicks\": %d,\n"
                                "  \"spellUnitTicks\": 1000,\n"
                                "  \"transitionTicks\": 2000,\n"
                                "  \"wetGainPerStep\": %d,\n"
                                "  \"wetFromMeltPerStep\": 1000,\n"
                                "  \"dryPerStep\": 1667,\n"
                                "  \"snowGainPerStep\": 2500,\n"
                                "  \"snowMeltWinterPerStep\": 417,\n"
                                "  \"snowMeltOtherPerStep\": 3334,\n"
                                "  \"snowMeltRainPerStep\": 3334\n"
                                "}\n"),
                           MinSpellTicks, WetGain);
}

FString MakeValidCameraJson(double BoundsHalfLength = 90000.0, int32 TiltSign = -1)
{
    return FString::Printf(TEXT("{\n"
                                "  \"schemaVersion\": 1,\n"
                                "  \"boundsHalfLengthCm\": %.1f,\n"
                                "  \"boundsHalfWidthCm\": 60000.0,\n"
                                "  \"edgeEaseStart\": 0.75,\n"
                                "  \"armMinCm\": 4000.0,\n"
                                "  \"armHomeCm\": 40000.0,\n"
                                "  \"armMaxCm\": 235000.0,\n"
                                "  \"zoomStepFactor\": 0.8,\n"
                                "  \"zoomTimeConstantS\": 0.08,\n"
                                "  \"autoPitchNearDeg\": 45.0,\n"
                                "  \"autoPitchFarDeg\": 68.0,\n"
                                "  \"pitchMinDeg\": 12.0,\n"
                                "  \"pitchMaxDeg\": 80.0,\n"
                                "  \"tiltDegPerCount\": 0.20,\n"
                                "  \"yawDegPerCount\": 0.25,\n"
                                "  \"tiltDragSign\": %d,\n"
                                "  \"yawKeyDegPerS\": 100.0,\n"
                                "  \"panSpeedPerArm\": 0.45,\n"
                                "  \"panFastMultiplier\": 2.5,\n"
                                "  \"moveTimeConstantS\": 0.12,\n"
                                "  \"edgePanZonePx\": 6,\n"
                                "  \"homeFocusCm\": [-15000.0, 5000.0],\n"
                                "  \"homeGlideS\": 0.6,\n"
                                "  \"horizontalFovDeg\": 70.0,\n"
                                "  \"treetopClearanceCm\": 2600.0,\n"
                                "  \"floorSweepRadiusCm\": 1000.0,\n"
                                "  \"fadeInnerCm\": 600.0,\n"
                                "  \"fadeOuterCm\": 1400.0,\n"
                                "  \"fadeMinOpacity\": 0.2\n"
                                "}\n"),
                           BoundsHalfLength, TiltSign);
}

FString MakeValidLookJson(float SunPeakDeg = 60.0f, float CloudDrift = 1200.0f, float GustBrightness = 0.08f)
{
    return FString::Printf(TEXT("{\n"
                                "  \"schemaVersion\": 1,\n"
                                "  \"sunPeakElevationDeg\": %.2f,\n"
                                "  \"moonPeakElevationDeg\": 45.0,\n"
                                "  \"autoExposureMinEv\": -3.0,\n"
                                "  \"autoExposureMaxEv\": 14.0,\n"
                                "  \"moods\": {\n"
                                "    \"Spring_Dawn\":  { \"keyLux\": 25000.0,  \"keyTempK\": 4000.0, \"fogDensity\": "
                                "0.015, \"saturation\": 1.00, \"exposureBias\": 0.0 },\n"
                                "    \"Spring_Day\":   { \"keyLux\": 95000.0,  \"keyTempK\": 5600.0, \"fogDensity\": "
                                "0.008, \"saturation\": 1.00, \"exposureBias\": 0.0 },\n"
                                "    \"Spring_Dusk\":  { \"keyLux\": 22000.0,  \"keyTempK\": 3400.0, \"fogDensity\": "
                                "0.010, \"saturation\": 1.00, \"exposureBias\": -0.3 },\n"
                                "    \"Spring_Night\": { \"keyLux\": 0.6,      \"keyTempK\": 8000.0, \"fogDensity\": "
                                "0.008, \"saturation\": 0.75, \"exposureBias\": -2.2 },\n"
                                "    \"Summer_Dawn\":  { \"keyLux\": 25000.0,  \"keyTempK\": 4200.0, \"fogDensity\": "
                                "0.012, \"saturation\": 1.00, \"exposureBias\": 0.0 },\n"
                                "    \"Summer_Day\":   { \"keyLux\": 100000.0, \"keyTempK\": 5800.0, \"fogDensity\": "
                                "0.006, \"saturation\": 1.05, \"exposureBias\": 0.0 },\n"
                                "    \"Summer_Dusk\":  { \"keyLux\": 22000.0,  \"keyTempK\": 3600.0, \"fogDensity\": "
                                "0.008, \"saturation\": 1.05, \"exposureBias\": -0.3 },\n"
                                "    \"Summer_Night\": { \"keyLux\": 0.6,      \"keyTempK\": 8000.0, \"fogDensity\": "
                                "0.006, \"saturation\": 0.75, \"exposureBias\": -2.2 },\n"
                                "    \"Autumn_Dawn\":  { \"keyLux\": 23000.0,  \"keyTempK\": 3800.0, \"fogDensity\": "
                                "0.018, \"saturation\": 1.05, \"exposureBias\": 0.0 },\n"
                                "    \"Autumn_Day\":   { \"keyLux\": 85000.0,  \"keyTempK\": 5400.0, \"fogDensity\": "
                                "0.010, \"saturation\": 1.05, \"exposureBias\": 0.0 },\n"
                                "    \"Autumn_Dusk\":  { \"keyLux\": 20000.0,  \"keyTempK\": 3200.0, \"fogDensity\": "
                                "0.012, \"saturation\": 1.05, \"exposureBias\": -0.3 },\n"
                                "    \"Autumn_Night\": { \"keyLux\": 0.6,      \"keyTempK\": 8000.0, \"fogDensity\": "
                                "0.010, \"saturation\": 0.75, \"exposureBias\": -2.2 },\n"
                                "    \"Winter_Dawn\":  { \"keyLux\": 20000.0,  \"keyTempK\": 4500.0, \"fogDensity\": "
                                "0.012, \"saturation\": 0.90, \"exposureBias\": 0.0 },\n"
                                "    \"Winter_Day\":   { \"keyLux\": 70000.0,  \"keyTempK\": 6200.0, \"fogDensity\": "
                                "0.008, \"saturation\": 0.90, \"exposureBias\": 0.0 },\n"
                                "    \"Winter_Dusk\":  { \"keyLux\": 18000.0,  \"keyTempK\": 3800.0, \"fogDensity\": "
                                "0.010, \"saturation\": 0.90, \"exposureBias\": -0.3 },\n"
                                "    \"Winter_Night\": { \"keyLux\": 0.6,      \"keyTempK\": 8500.0, \"fogDensity\": "
                                "0.008, \"saturation\": 0.70, \"exposureBias\": -2.2 }\n"
                                "  },\n"
                                "  \"weatherModifiers\": {\n"
                                "    \"Overcast\": { \"keyLuxScale\": 0.25, \"fogDensityAdd\": 0.004, "
                                "\"saturationScale\": 0.90, \"exposureBiasAdd\": -0.2 },\n"
                                "    \"Rain\":     { \"keyLuxScale\": 0.20, \"fogDensityAdd\": 0.012, "
                                "\"saturationScale\": 0.85, \"exposureBiasAdd\": -0.3 },\n"
                                "    \"Mist\":     { \"keyLuxScale\": 0.70, \"fogDensityAdd\": 0.000, "
                                "\"saturationScale\": 0.95, \"exposureBiasAdd\":  0.0 },\n"
                                "    \"Snow\":     { \"keyLuxScale\": 0.30, \"fogDensityAdd\": 0.010, "
                                "\"saturationScale\": 0.85, \"exposureBiasAdd\":  0.1 }\n"
                                "  },\n"
                                "  \"motion\": {\n"
                                "    \"cloudDriftCmPerS\": %.2f,\n"
                                "    \"riverFlowCmPerS\": 120.0,\n"
                                "    \"streamFlowCmPerS\": 220.0,\n"
                                "    \"treeSwayMaxCm\": 45.0,\n"
                                "    \"treeSwayPeriodS\": 4.5,\n"
                                "    \"grassSwayMaxCm\": 12.0,\n"
                                "    \"gustWavelengthCm\": 4000.0,\n"
                                "    \"gustSpeedCmPerS\": 500.0,\n"
                                "    \"gustBrightness\": %.4f\n"
                                "  }\n"
                                "}\n"),
                           SunPeakDeg, CloudDrift, GustBrightness);
}

void WriteAllValidFiles(const FString& DataDir)
{
    FFileHelper::SaveStringToFile(MakeValidClockJson(), *(DataDir / TEXT("clock.json")));
    FFileHelper::SaveStringToFile(MakeValidWeatherJson(), *(DataDir / TEXT("weather.json")));
    FFileHelper::SaveStringToFile(MakeValidCameraJson(), *(DataDir / TEXT("camera.json")));
    FFileHelper::SaveStringToFile(MakeValidLookJson(), *(DataDir / TEXT("look.json")));
}

FString PadToExactBytes(const FString& BaseJson, int32 TargetBytes)
{
    FString Out = BaseJson;
    if (Out.Len() < TargetBytes)
    {
        Out.Reserve(TargetBytes);
        while (Out.Len() < TargetBytes)
        {
            Out.AppendChar(TEXT(' '));
        }
    }
    return Out;
}

bool VerifySingleWarningForFile(FAutomationTestBase& Test, const FMurimWarningCapture& Capture, const TCHAR* FileName,
                                const TCHAR* CaseName)
{
    const FString Context = FString::Printf(TEXT("T-ENG-01 [%s - %s]"), FileName, CaseName);
    const TArray<FMurimCapturedWarning> Warnings = Capture.GetWarningsSnapshot();
    if (!Test.TestEqual(Context + TEXT(" warning count"), Warnings.Num(), 1))
    {
        return false;
    }
    const FString& Msg = Warnings[0].Message;
    const bool bHasFilename = Msg.Contains(FileName);
    const bool bHasPathSep = Msg.Contains(TEXT("/")) || Msg.Contains(TEXT("\\"));
    Test.TestTrue(Context + TEXT(" contains filename"), bHasFilename);
    Test.TestFalse(Context + TEXT(" contains no directory separator"), bHasPathSep);
    return bHasFilename && !bHasPathSep;
}

bool VerifyClockDefaults(FAutomationTestBase& Test, const Murim::FClockConfig& Clock, const TCHAR* Context)
{
    const Murim::FClockConfig Def;
    bool bOk = true;
    bOk &= Test.TestEqual(FString(Context) + TEXT(" ordinaryTicksPerSecond"), Clock.OrdinaryTicksPerSecond,
                          Def.OrdinaryTicksPerSecond);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" speedMultipliers"), Clock.SpeedMultipliers, Def.SpeedMultipliers);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" daysPerSeason"), Clock.DaysPerSeason, Def.DaysPerSeason);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" startTickOfDay"), Clock.StartTickOfDay, Def.StartTickOfDay);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" seasonBlendTicks"), Clock.SeasonBlendTicks, Def.SeasonBlendTicks);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" leafRampTicks"), Clock.LeafRampTicks, Def.LeafRampTicks);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" maxRealDeltaSeconds"), Clock.MaxRealDeltaSeconds,
                          Def.MaxRealDeltaSeconds);
    return bOk;
}

bool VerifyWeatherDefaults(FAutomationTestBase& Test, const Murim::FWeatherConfig& Weather, const TCHAR* Context)
{
    const Murim::FWeatherConfig Def;
    bool bOk = true;
    bOk &= Test.TestEqual(FString(Context) + TEXT(" spellsPerSeason"), Weather.SpellsPerSeason, Def.SpellsPerSeason);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" bagSpring"), Weather.BagSpring, Def.BagSpring);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" minSpellTicks"), Weather.MinSpellTicks, Def.MinSpellTicks);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" transitionTicks"), Weather.TransitionTicks, Def.TransitionTicks);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" wetGainPerStep"), Weather.WetGainPerStep, Def.WetGainPerStep);
    return bOk;
}

bool VerifyCameraDefaults(FAutomationTestBase& Test, const FMurimCameraConfig& Camera, const TCHAR* Context)
{
    const FMurimCameraConfig Def;
    bool bOk = true;
    bOk &= Test.TestEqual(FString(Context) + TEXT(" boundsHalfLengthCm"), Camera.BoundsHalfLengthCm,
                          Def.BoundsHalfLengthCm);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" armHomeCm"), Camera.ArmHomeCm, Def.ArmHomeCm);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" tiltDragSign"), Camera.TiltDragSign, Def.TiltDragSign);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" homeFocusCm"), Camera.HomeFocusCm, Def.HomeFocusCm);
    return bOk;
}

bool VerifyLookDefaults(FAutomationTestBase& Test, const FMurimLookConfig& Look, const TCHAR* Context)
{
    const FMurimLookConfig Def;
    bool bOk = true;
    bOk &= Test.TestEqual(FString(Context) + TEXT(" sunPeakElevationDeg"), Look.SunPeakElevationDeg,
                          Def.SunPeakElevationDeg);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" Spring_Day.keyLux"),
                          Look.GetMood(Murim::ESeason::Spring, Murim::EDayPhase::Day).KeyLux,
                          Def.GetMood(Murim::ESeason::Spring, Murim::EDayPhase::Day).KeyLux);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" cloudDriftCmPerS"), Look.Motion.CloudDriftCmPerS,
                          Def.Motion.CloudDriftCmPerS);
    bOk &= Test.TestEqual(FString(Context) + TEXT(" gustBrightness"), Look.Motion.GustBrightness,
                          Def.Motion.GustBrightness);
    return bOk;
}

void VerifyDefaultsForFile(FAutomationTestBase& Test, const FMurimLoadedConfigs& Configs, int32 FileIndex,
                           const TCHAR* CaseName)
{
    switch (FileIndex)
    {
        case 0:
            VerifyClockDefaults(Test, Configs.Clock, CaseName);
            break;
        case 1:
            VerifyWeatherDefaults(Test, Configs.Weather, CaseName);
            break;
        case 2:
            VerifyCameraDefaults(Test, Configs.Camera, CaseName);
            break;
        case 3:
            VerifyLookDefaults(Test, Configs.Look, CaseName);
            break;
        default:
            break;
    }
}

void VerifyMpcScalar(FAutomationTestBase& Test, UMaterialParameterCollectionInstance* MpcInst, const TCHAR* Name,
                     float Expected, float Tolerance = 0.01f)
{
    float Actual = 0.0f;
    const bool bFound = MpcInst->GetScalarParameterValue(FName(Name), Actual);
    Test.TestTrue(FString::Printf(TEXT("T-ENG-02 MPC scalar %s exists"), Name), bFound);
    Test.TestTrue(
        FString::Printf(TEXT("T-ENG-02 MPC scalar %s matches (actual=%.4f expected=%.4f)"), Name, Actual, Expected),
        FMath::IsNearlyEqual(Actual, Expected, Tolerance));
}

void VerifyAllMpcWorldScalars(FAutomationTestBase& Test, UMaterialParameterCollectionInstance* MpcInst,
                              const UMurimWorldSubsystem* Subsystem)
{
    const Murim::FCalendarDate Date = Subsystem->GetDate();
    const Murim::FSeasonBlend Blend = Subsystem->GetSeasonBlend();
    const Murim::FWeatherSample Weather = Subsystem->GetWeather();
    const Murim::FSurfaceState Surface = Subsystem->GetSurface();
    const FMurimLookMotionConfig& Motion = Subsystem->GetLookConfig().Motion;
    const float BlendT = static_cast<float>(Blend.Permille) / 1000.0f;

    VerifyMpcScalar(Test, MpcInst, TEXT("AmbientTime"), static_cast<float>(Subsystem->GetAmbientSeconds()));
    VerifyMpcScalar(Test, MpcInst, TEXT("CloudTime"),
                    static_cast<float>(static_cast<double>(Subsystem->GetTick()) / 100.0), 0.02f);
    VerifyMpcScalar(Test, MpcInst, TEXT("DayFraction"),
                    static_cast<float>(Date.TickOfDay) / static_cast<float>(Murim::TicksPerDay), 0.001f);
    VerifyMpcScalar(Test, MpcInst, TEXT("SeasonFrom"), static_cast<float>(static_cast<int32>(Blend.From)));
    VerifyMpcScalar(Test, MpcInst, TEXT("SeasonTo"), static_cast<float>(static_cast<int32>(Blend.To)));
    VerifyMpcScalar(Test, MpcInst, TEXT("SeasonAlpha"), FMath::SmoothStep(0.0f, 1.0f, BlendT), 0.001f);
    VerifyMpcScalar(Test, MpcInst, TEXT("Wetness"),
                    static_cast<float>(Surface.WetnessPpm) / static_cast<float>(Murim::MaxSurfacePpm), 0.001f);
    VerifyMpcScalar(Test, MpcInst, TEXT("SnowCover"),
                    static_cast<float>(Surface.SnowPpm) / static_cast<float>(Murim::MaxSurfacePpm), 0.001f);
    VerifyMpcScalar(Test, MpcInst, TEXT("RainAmount"), static_cast<float>(Weather.RainPermille) / 1000.0f, 0.001f);
    VerifyMpcScalar(Test, MpcInst, TEXT("SnowAmount"), static_cast<float>(Weather.SnowPermille) / 1000.0f, 0.001f);
    VerifyMpcScalar(Test, MpcInst, TEXT("LeafFall"), static_cast<float>(Subsystem->GetLeafFallPermille()) / 1000.0f,
                    0.001f);
    VerifyMpcScalar(Test, MpcInst, TEXT("CloudDriftCmPerS"), Motion.CloudDriftCmPerS);
    VerifyMpcScalar(Test, MpcInst, TEXT("RiverFlowCmPerS"), Motion.RiverFlowCmPerS);
    VerifyMpcScalar(Test, MpcInst, TEXT("StreamFlowCmPerS"), Motion.StreamFlowCmPerS);
    VerifyMpcScalar(Test, MpcInst, TEXT("TreeSwayMaxCm"), Motion.TreeSwayMaxCm);
    VerifyMpcScalar(Test, MpcInst, TEXT("TreeSwayPeriodS"), Motion.TreeSwayPeriodS);
    VerifyMpcScalar(Test, MpcInst, TEXT("GrassSwayMaxCm"), Motion.GrassSwayMaxCm);
    VerifyMpcScalar(Test, MpcInst, TEXT("GustWavelengthCm"), Motion.GustWavelengthCm);
    VerifyMpcScalar(Test, MpcInst, TEXT("GustSpeedCmPerS"), Motion.GustSpeedCmPerS);
    VerifyMpcScalar(Test, MpcInst, TEXT("GustBrightness"), Motion.GustBrightness, 0.001f);
}
} // namespace

// T-ENG-01: Validated JSON config loading, size/depth/schema/range fallbacks, and clean LogMurim warnings.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameConfigLoaderTest, "Murim.Game.World.T_ENG_01_ConfigLoading", WorldTestFlags)

bool FMurimGameConfigLoaderTest::RunTest(const FString& Parameters)
{
    const FString TempRoot =
        FPaths::ProjectSavedDir() / (TEXT("Tests/ConfigLoader_") + FGuid::NewGuid().ToString(EGuidFormats::Digits));
    const FString DataDir = TempRoot / TEXT("Data");
    IFileManager::Get().MakeDirectory(*DataDir, true);

    FMurimWarningCapture Capture;
    GLog->AddOutputDevice(&Capture);

    ON_SCOPE_EXIT
    {
        GLog->RemoveOutputDevice(&Capture);
        IFileManager::Get().DeleteDirectory(*TempRoot, false, true);
    };

    // 1. Valid custom files: values read, zero warnings.
    WriteAllValidFiles(DataDir);
    {
        Capture.Reset();
        const FMurimLoadedConfigs Loaded = FMurimConfigLoader::LoadAll(TempRoot);
        TestEqual(TEXT("T-ENG-01 valid LoadAll warning count"), Capture.GetWarningsSnapshot().Num(), 0);
        TestEqual(TEXT("T-ENG-01 valid LoadAll WarningCount"), Loaded.WarningCount, 0);
        TestEqual(TEXT("T-ENG-01 valid clock ordinaryTicksPerSecond"), Loaded.Clock.OrdinaryTicksPerSecond, 200);
        TestEqual(TEXT("T-ENG-01 valid weather wetGainPerStep"), Loaded.Weather.WetGainPerStep, 6000);
        TestEqual(TEXT("T-ENG-01 valid camera boundsHalfLengthCm"), Loaded.Camera.BoundsHalfLengthCm, 90000.0);
        TestEqual(TEXT("T-ENG-01 valid camera tiltDragSign"), Loaded.Camera.TiltDragSign, -1);
        TestEqual(TEXT("T-ENG-01 valid look sunPeakElevationDeg"), Loaded.Look.SunPeakElevationDeg, 60.0f);
        TestEqual(TEXT("T-ENG-01 valid look Spring_Day.keyLux"),
                  Loaded.Look.GetMood(Murim::ESeason::Spring, Murim::EDayPhase::Day).KeyLux, 95000.0f);
        TestEqual(TEXT("T-ENG-01 valid look motion.cloudDriftCmPerS"), Loaded.Look.Motion.CloudDriftCmPerS, 1200.0f);
    }

    const TCHAR* FileNames[4] = {TEXT("clock.json"), TEXT("weather.json"), TEXT("camera.json"), TEXT("look.json")};
    const FString OutOfRangePayloads[4] = {
        MakeValidClockJson(5, 8),
        MakeValidWeatherJson(100, 6000),
        MakeValidCameraJson(5000.0, -1),
        MakeValidLookJson(60.0f, 1200.0f, 0.95f),
    };

    for (int32 Idx = 0; Idx < 4; ++Idx)
    {
        const FString TargetPath = DataDir / FileNames[Idx];

        // 2. Missing
        WriteAllValidFiles(DataDir);
        IFileManager::Get().Delete(*TargetPath);
        Capture.Reset();
        VerifyDefaultsForFile(*this, FMurimConfigLoader::LoadAll(TempRoot), Idx, TEXT("missing"));
        VerifySingleWarningForFile(*this, Capture, FileNames[Idx], TEXT("missing"));

        // 3. 65,537 bytes
        WriteAllValidFiles(DataDir);
        FFileHelper::SaveStringToFile(PadToExactBytes(TEXT("{\"schemaVersion\":1}"), 65537), *TargetPath,
                                      FFileHelper::EEncodingOptions::ForceAnsi);
        Capture.Reset();
        VerifyDefaultsForFile(*this, FMurimConfigLoader::LoadAll(TempRoot), Idx, TEXT("65537_bytes"));
        VerifySingleWarningForFile(*this, Capture, FileNames[Idx], TEXT("65537_bytes"));

        // 4. Malformed JSON
        WriteAllValidFiles(DataDir);
        FFileHelper::SaveStringToFile(TEXT("{ bad json "), *TargetPath);
        Capture.Reset();
        VerifyDefaultsForFile(*this, FMurimConfigLoader::LoadAll(TempRoot), Idx, TEXT("malformed_json"));
        VerifySingleWarningForFile(*this, Capture, FileNames[Idx], TEXT("malformed_json"));

        // 5. schemaVersion 2
        WriteAllValidFiles(DataDir);
        FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\": 2}"), *TargetPath);
        Capture.Reset();
        VerifyDefaultsForFile(*this, FMurimConfigLoader::LoadAll(TempRoot), Idx, TEXT("schemaVersion_2"));
        VerifySingleWarningForFile(*this, Capture, FileNames[Idx], TEXT("schemaVersion_2"));

        // 6. One field out of range
        WriteAllValidFiles(DataDir);
        FFileHelper::SaveStringToFile(OutOfRangePayloads[Idx], *TargetPath);
        Capture.Reset();
        VerifyDefaultsForFile(*this, FMurimConfigLoader::LoadAll(TempRoot), Idx, TEXT("out_of_range"));
        VerifySingleWarningForFile(*this, Capture, FileNames[Idx], TEXT("out_of_range"));

        // 7. Nesting 5 deep
        WriteAllValidFiles(DataDir);
        FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\": 1, \"a\": {\"b\": {\"c\": {\"d\": [1]}}}}"),
                                      *TargetPath);
        Capture.Reset();
        VerifyDefaultsForFile(*this, FMurimConfigLoader::LoadAll(TempRoot), Idx, TEXT("depth_5"));
        VerifySingleWarningForFile(*this, Capture, FileNames[Idx], TEXT("depth_5"));
    }

    // Cross-file fallback: daysPerSeason=2 fails default weather (8 * 8000 = 64000 > 48000), so both fall back.
    WriteAllValidFiles(DataDir);
    FFileHelper::SaveStringToFile(MakeValidClockJson(100, 2), *(DataDir / TEXT("clock.json")));
    Capture.Reset();
    {
        const FMurimLoadedConfigs Loaded = FMurimConfigLoader::LoadAll(TempRoot);
        VerifyWeatherDefaults(*this, Loaded.Weather, TEXT("cross_rule"));
        VerifyClockDefaults(*this, Loaded.Clock, TEXT("cross_rule"));
        TestEqual(TEXT("T-ENG-01 cross-rule emits two warnings (weather then clock)"),
                  Capture.GetWarningsSnapshot().Num(), 2);
    }

    return true;
}

// T-ENG-02: UMurimWorldSubsystem simulation/ambient clocks, MPC_World updates, events, holds, and seeds.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGameWorldSubsystemTest, "Murim.Game.World.T_ENG_02_WorldSubsystem",
                                 WorldTestFlags)

bool FMurimGameWorldSubsystemTest::RunTest(const FString& Parameters)
{
    UWorld* TestWorld = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MurimWorldSubsystemTestWorld"));
    TestNotNull(TEXT("T-ENG-02 created isolated test world"), TestWorld);
    if (!TestWorld)
    {
        return false;
    }

    UMurimWorldSubsystem* Subsystem = TestWorld->GetSubsystem<UMurimWorldSubsystem>();
    TestNotNull(TEXT("T-ENG-02 subsystem initialized"), Subsystem);
    if (!Subsystem)
    {
        TestWorld->DestroyWorld(false);
        return false;
    }

    int32 DateChangedCount = 0;
    int32 WeatherChangedCount = 0;
    int32 ClockStateChangedCount = 0;
    const FDelegateHandle DateHandle =
        Subsystem->OnDateChanged.AddLambda([&DateChangedCount]() { ++DateChangedCount; });
    const FDelegateHandle WeatherHandle =
        Subsystem->OnWeatherChanged.AddLambda([&WeatherChangedCount]() { ++WeatherChangedCount; });
    const FDelegateHandle ClockHandle =
        Subsystem->OnClockStateChanged.AddLambda([&ClockStateChangedCount]() { ++ClockStateChangedCount; });

    ON_SCOPE_EXIT
    {
        if (TestWorld)
        {
            if (Subsystem)
            {
                Subsystem->OnDateChanged.Remove(DateHandle);
                Subsystem->OnWeatherChanged.Remove(WeatherHandle);
                Subsystem->OnClockStateChanged.Remove(ClockHandle);
            }
            TestWorld->DestroyWorld(false);
        }
    };

    // Fresh state starts with Loading hold set.
    TestFalse(TEXT("T-ENG-02 starts paused by Loading hold"), Subsystem->IsRunning());
    const int64 InitialTick = Subsystem->GetTick();
    for (int32 Frame = 0; Frame < 120; ++Frame)
    {
        Subsystem->Tick(1.0f / 60.0f);
    }
    TestEqual(TEXT("T-ENG-02 tick unchanged while Loading hold set"), Subsystem->GetTick(), InitialTick);
    TestEqual(TEXT("T-ENG-02 ambient unchanged while Loading hold set"), Subsystem->GetAmbientSeconds(), 0.0);

    // Clear Loading hold and select Fastest.
    Subsystem->SetHold(Murim::EHold::Loading, false);
    TestTrue(TEXT("T-ENG-02 running after clearing Loading hold"), Subsystem->IsRunning());
    TestEqual(TEXT("T-ENG-02 OnClockStateChanged fired on hold clear"), ClockStateChangedCount, 1);

    Subsystem->SelectSpeed(Murim::EClockSpeed::Fastest);
    TestEqual(TEXT("T-ENG-02 OnClockStateChanged fired on SelectSpeed"), ClockStateChangedCount, 2);

    const int64 TickBeforeFastest = Subsystem->GetTick();
    const double AmbientBeforeFastest = Subsystem->GetAmbientSeconds();
    const float CloudTimeBefore = static_cast<float>(static_cast<double>(TickBeforeFastest) / 100.0);
    for (int32 Frame = 0; Frame < 120; ++Frame)
    {
        Subsystem->Tick(1.0f / 60.0f);
    }
    const int64 TickDelta = Subsystem->GetTick() - TickBeforeFastest;
    const double AmbientDelta = Subsystem->GetAmbientSeconds() - AmbientBeforeFastest;
    const float CloudTimeDelta =
        static_cast<float>(static_cast<double>(Subsystem->GetTick()) / 100.0) - CloudTimeBefore;

    TestTrue(TEXT("T-ENG-02 Fastest 120 frames adds 1600 +- 1 ticks"), FMath::Abs(TickDelta - 1600) <= 1);
    TestTrue(TEXT("T-ENG-02 Fastest 120 frames adds 2.0s ambient"), FMath::IsNearlyEqual(AmbientDelta, 2.0, 0.002));
    TestTrue(TEXT("T-ENG-02 Fastest 120 frames adds 16.0 CloudTime"),
             FMath::IsNearlyEqual(CloudTimeDelta, 16.0f, 0.02f));

    // Verify all 20 subsystem-owned MPC_World scalars if the asset exists in Content/World/.
    UMaterialParameterCollectionInstance* MpcInst = nullptr;
    if (FPackageName::DoesPackageExist(TEXT("/Game/World/MPC_World")))
    {
        UMaterialParameterCollection* Mpc =
            LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/World/MPC_World.MPC_World"));
        TestNotNull(TEXT("T-ENG-02 MPC_World asset loaded"), Mpc);
        if (Mpc)
        {
            MpcInst = TestWorld->GetParameterCollectionInstance(Mpc);
            TestNotNull(TEXT("T-ENG-02 MPC_World instance valid"), MpcInst);
            if (MpcInst)
            {
                VerifyAllMpcWorldScalars(*this, MpcInst, Subsystem);
            }
        }
    }
    else
    {
        AddInfo(TEXT(
            "T-ENG-02: /Game/World/MPC_World not yet present; MPC_World scalar check deferred until asset exists."));
    }

    // Paused state freezes Tick, AmbientSeconds, and CloudTime.
    Subsystem->TogglePause();
    TestFalse(TEXT("T-ENG-02 paused after TogglePause"), Subsystem->IsRunning());
    TestEqual(TEXT("T-ENG-02 OnClockStateChanged fired on pause"), ClockStateChangedCount, 3);
    const int64 TickPaused = Subsystem->GetTick();
    const double AmbientPaused = Subsystem->GetAmbientSeconds();
    for (int32 Frame = 0; Frame < 120; ++Frame)
    {
        Subsystem->Tick(1.0f / 60.0f);
    }
    TestEqual(TEXT("T-ENG-02 tick unchanged while paused"), Subsystem->GetTick(), TickPaused);
    TestEqual(TEXT("T-ENG-02 ambient unchanged while paused"), Subsystem->GetAmbientSeconds(), AmbientPaused);

    // Resume, then test Menu hold.
    Subsystem->TogglePause();
    Subsystem->SetHold(Murim::EHold::Menu, true);
    TestFalse(TEXT("T-ENG-02 stopped under Menu hold"), Subsystem->IsRunning());
    for (int32 Frame = 0; Frame < 120; ++Frame)
    {
        Subsystem->Tick(1.0f / 60.0f);
    }
    TestEqual(TEXT("T-ENG-02 tick unchanged under Menu hold"), Subsystem->GetTick(), TickPaused);
    TestEqual(TEXT("T-ENG-02 ambient unchanged under Menu hold"), Subsystem->GetAmbientSeconds(), AmbientPaused);
    Subsystem->SetHold(Murim::EHold::Menu, false);

    // OnDateChanged fires once when Day changes across midnight/dawn boundary.
    Subsystem->SelectSpeed(Murim::EClockSpeed::Ordinary);
    Subsystem->DevSetTime(1, Murim::ESeason::Spring, 1, 23995);
    DateChangedCount = 0;
    Subsystem->Tick(0.1f); // +10 ticks -> TickOfDay 5, Day 2
    TestEqual(TEXT("T-ENG-02 OnDateChanged fired once on Day 1->2"), DateChangedCount, 1);
    Subsystem->Tick(0.1f); // still Day 2
    TestEqual(TEXT("T-ENG-02 OnDateChanged does not re-fire on same day"), DateChangedCount, 1);

    // OnWeatherChanged fires once on spell transition.
    const int32 SeasonTicks = Subsystem->GetClockConfig().DaysPerSeason * Murim::TicksPerDay;
    const TPair<Murim::EWeather, int32> Spells[] = {
        TPair<Murim::EWeather, int32>(Murim::EWeather::Clear, 25000),
        TPair<Murim::EWeather, int32>(Murim::EWeather::Rain, SeasonTicks - 25000),
    };
    Subsystem->DevSetTime(1, Murim::ESeason::Spring, 2, 995);
    Subsystem->DevSetSeasonSpells(Murim::ESeason::Spring, Spells, Murim::EWeather::Clear);
    WeatherChangedCount = 0;
    Subsystem->Tick(0.1f); // +10 ticks -> crosses 25000 into Rain
    TestEqual(TEXT("T-ENG-02 OnWeatherChanged fired once on Clear->Rain"), WeatherChangedCount, 1);
    Subsystem->Tick(0.1f);
    TestEqual(TEXT("T-ENG-02 OnWeatherChanged does not re-fire during blend"), WeatherChangedCount, 1);

    if (MpcInst)
    {
        Subsystem->DevSetSurface(450000, 125000);
        Subsystem->DevSetTime(1, Murim::ESeason::Autumn, 3, 12000);
        VerifyAllMpcWorldScalars(*this, MpcInst, Subsystem);
    }

    // Seed resolution with -MurimSeed and default UTC tick folding.
    TestEqual(TEXT("T-ENG-02 ResolveLaunchSeed honors -MurimSeed"),
              UMurimWorldSubsystem::ResolveLaunchSeed(TEXT("-MurimSeed=424242")), 424242);
    const int32 SeedA = UMurimWorldSubsystem::ResolveLaunchSeed(TEXT(""));
    const int64 StartUtc = FDateTime::UtcNow().GetTicks();
    while (FDateTime::UtcNow().GetTicks() == StartUtc)
    {
    }
    const int32 SeedB = UMurimWorldSubsystem::ResolveLaunchSeed(TEXT(""));
    TestNotEqual(TEXT("T-ENG-02 default seeds differ at distinct UTC ticks"), SeedA, SeedB);

    // Overlapping worlds keep Murim.* console commands registered until the last subsystem tears down.
    UWorld* TestWorld2 = UWorld::CreateWorld(EWorldType::Game, false, TEXT("MurimWorldSubsystemTestWorld2"));
    TestNotNull(TEXT("T-ENG-02 created second overlapping test world"), TestWorld2);
    if (TestWorld2)
    {
        UMurimWorldSubsystem* Subsystem2 = TestWorld2->GetSubsystem<UMurimWorldSubsystem>();
        TestNotNull(TEXT("T-ENG-02 second subsystem initialized"), Subsystem2);
        Subsystem->OnDateChanged.Remove(DateHandle);
        Subsystem->OnWeatherChanged.Remove(WeatherHandle);
        Subsystem->OnClockStateChanged.Remove(ClockHandle);
        Subsystem = nullptr;
        TestWorld->DestroyWorld(false);
        TestWorld = nullptr;

#if !UE_BUILD_SHIPPING
        TestNotNull(TEXT("T-ENG-02 Murim.SetTime remains registered while second subsystem is active"),
                    IConsoleManager::Get().FindConsoleObject(TEXT("Murim.SetTime")));
#endif
        TestWorld2->DestroyWorld(false);
        TestWorld2 = nullptr;
#if !UE_BUILD_SHIPPING
        TestNull(TEXT("T-ENG-02 Murim.SetTime unregistered after last subsystem tears down"),
                 IConsoleManager::Get().FindConsoleObject(TEXT("Murim.SetTime")));
#endif
    }

    return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
