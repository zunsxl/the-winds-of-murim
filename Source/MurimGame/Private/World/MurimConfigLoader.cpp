#include "World/MurimConfigLoader.h"

#include "Containers/ArrayView.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "HAL/FileManager.h"
#include "Math/UnrealMathUtility.h"
#include "Misc/FileHelper.h"
#include "MurimGameModule.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
struct FIntBinding
{
    const TCHAR* Name = nullptr;
    int32* Target = nullptr;
};

struct FDoubleBinding
{
    const TCHAR* Name = nullptr;
    double* Target = nullptr;
};

struct FFloatBinding
{
    const TCHAR* Name = nullptr;
    float* Target = nullptr;
};

struct FIntArrayBinding
{
    const TCHAR* Name = nullptr;
    TArray<int32>* Target = nullptr;
};

void LogConfigFallback(const TCHAR* FileName, const TCHAR* TokenOrField, int32& WarningCount)
{
    ++WarningCount;
    UE_LOG(LogMurim, Warning, TEXT("Config fallback [%s]: %s"), FileName, TokenOrField);
}

const TCHAR* ValidateJsonStructure(const TSharedPtr<FJsonValue>& Value, int32 Depth);

const TCHAR* ValidateContainerChild(const TSharedPtr<FJsonValue>& Child, int32 NextDepth)
{
    if (!Child.IsValid())
    {
        return nullptr;
    }
    if (Child->Type != EJson::Object && Child->Type != EJson::Array)
    {
        return nullptr;
    }
    return ValidateJsonStructure(Child, NextDepth);
}

const TCHAR* ValidateJsonStructure(const TSharedPtr<FJsonValue>& Value, int32 Depth)
{
    if (!Value.IsValid())
    {
        return TEXT("json");
    }
    if (Value->Type == EJson::Object)
    {
        if (Depth > FMurimConfigLoader::MaxJsonDepth)
        {
            return TEXT("depth");
        }
        for (const TPair<FString, TSharedPtr<FJsonValue>>& Entry : Value->AsObject()->Values)
        {
            if (const TCHAR* Error = ValidateContainerChild(Entry.Value, Depth + 1))
            {
                return Error;
            }
        }
    }
    else if (Value->Type == EJson::Array)
    {
        if (Depth > FMurimConfigLoader::MaxJsonDepth)
        {
            return TEXT("depth");
        }
        const TArray<TSharedPtr<FJsonValue>>& Arr = Value->AsArray();
        if (Arr.Num() > FMurimConfigLoader::MaxJsonArrayLength)
        {
            return TEXT("arrayLength");
        }
        for (const TSharedPtr<FJsonValue>& Elem : Arr)
        {
            if (const TCHAR* Error = ValidateContainerChild(Elem, Depth + 1))
            {
                return Error;
            }
        }
    }
    return nullptr;
}

bool TryReadStrictIntValue(const TSharedPtr<FJsonValue>& Value, int32& OutInt)
{
    double Number = 0.0;
    if (!Value.IsValid() || Value->Type != EJson::Number || !Value->TryGetNumber(Number))
    {
        return false;
    }
    if (!FMath::IsFinite(Number) || FMath::FloorToDouble(Number) != Number)
    {
        return false;
    }
    if (Number < static_cast<double>(MIN_int32) || Number > static_cast<double>(MAX_int32))
    {
        return false;
    }
    OutInt = static_cast<int32>(Number);
    return true;
}

bool TryReadFiniteDoubleValue(const TSharedPtr<FJsonValue>& Value, double& OutDouble)
{
    double Number = 0.0;
    if (!Value.IsValid() || Value->Type != EJson::Number || !Value->TryGetNumber(Number))
    {
        return false;
    }
    if (!FMath::IsFinite(Number))
    {
        return false;
    }
    OutDouble = Number;
    return true;
}

bool TryReadStrictIntField(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Name, int32& OutInt)
{
    return Obj.IsValid() && TryReadStrictIntValue(Obj->TryGetField(Name), OutInt);
}

bool TryReadFiniteDoubleField(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Name, double& OutDouble)
{
    return Obj.IsValid() && TryReadFiniteDoubleValue(Obj->TryGetField(Name), OutDouble);
}

bool TryReadIntArrayField(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Name, TArray<int32>& OutArray)
{
    const TSharedPtr<FJsonValue> Field = Obj.IsValid() ? Obj->TryGetField(Name) : nullptr;
    if (!Field.IsValid() || Field->Type != EJson::Array)
    {
        return false;
    }
    const TArray<TSharedPtr<FJsonValue>>& Source = Field->AsArray();
    OutArray.Reset(Source.Num());
    for (const TSharedPtr<FJsonValue>& Elem : Source)
    {
        int32 Parsed = 0;
        if (!TryReadStrictIntValue(Elem, Parsed))
        {
            return false;
        }
        OutArray.Add(Parsed);
    }
    return true;
}

const TCHAR* ReadIntBindings(const TSharedPtr<FJsonObject>& Obj, TConstArrayView<FIntBinding> Bindings)
{
    for (const FIntBinding& Binding : Bindings)
    {
        if (!TryReadStrictIntField(Obj, Binding.Name, *Binding.Target))
        {
            return Binding.Name;
        }
    }
    return nullptr;
}

const TCHAR* ReadDoubleBindings(const TSharedPtr<FJsonObject>& Obj, TConstArrayView<FDoubleBinding> Bindings)
{
    for (const FDoubleBinding& Binding : Bindings)
    {
        if (!TryReadFiniteDoubleField(Obj, Binding.Name, *Binding.Target))
        {
            return Binding.Name;
        }
    }
    return nullptr;
}

const TCHAR* ReadFloatBindings(const TSharedPtr<FJsonObject>& Obj, TConstArrayView<FFloatBinding> Bindings)
{
    for (const FFloatBinding& Binding : Bindings)
    {
        double Parsed = 0.0;
        if (!TryReadFiniteDoubleField(Obj, Binding.Name, Parsed))
        {
            return Binding.Name;
        }
        const float AsFloat = static_cast<float>(Parsed);
        if (!FMath::IsFinite(AsFloat))
        {
            return Binding.Name;
        }
        *Binding.Target = AsFloat;
    }
    return nullptr;
}

const TCHAR* ReadIntArrayBindings(const TSharedPtr<FJsonObject>& Obj, TConstArrayView<FIntArrayBinding> Bindings)
{
    for (const FIntArrayBinding& Binding : Bindings)
    {
        if (!TryReadIntArrayField(Obj, Binding.Name, *Binding.Target))
        {
            return Binding.Name;
        }
    }
    return nullptr;
}

bool LoadValidatedJsonObject(const FString& ContentDir, const TCHAR* FileName, TSharedPtr<FJsonObject>& OutObj,
                             int32& WarningCount)
{
    const FString FilePath = FPaths::Combine(ContentDir, TEXT("Data"), FileName);
    const int64 FileSize = IFileManager::Get().FileSize(*FilePath);
    if (FileSize < 0)
    {
        LogConfigFallback(FileName, TEXT("missing"), WarningCount);
        return false;
    }
    if (FileSize > FMurimConfigLoader::MaxConfigFileBytes)
    {
        LogConfigFallback(FileName, TEXT("oversized"), WarningCount);
        return false;
    }
    FString JsonText;
    if (!FFileHelper::LoadFileToString(JsonText, *FilePath))
    {
        LogConfigFallback(FileName, TEXT("json"), WarningCount);
        return false;
    }
    TSharedPtr<FJsonValue> RootValue;
    const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonText);
    if (!FJsonSerializer::Deserialize(Reader, RootValue) || !RootValue.IsValid() || RootValue->Type != EJson::Object)
    {
        LogConfigFallback(FileName, TEXT("json"), WarningCount);
        return false;
    }
    if (const TCHAR* StructError = ValidateJsonStructure(RootValue, 1))
    {
        LogConfigFallback(FileName, StructError, WarningCount);
        return false;
    }
    OutObj = RootValue->AsObject();
    int32 SchemaVersion = 0;
    if (!TryReadStrictIntField(OutObj, TEXT("schemaVersion"), SchemaVersion) || SchemaVersion != 1)
    {
        LogConfigFallback(FileName, TEXT("schemaVersion"), WarningCount);
        return false;
    }
    return true;
}

TOptional<FString> ParseClockConfig(const TSharedPtr<FJsonObject>& Obj, Murim::FClockConfig& Out)
{
    const FIntBinding Ints[] = {
        {TEXT("ordinaryTicksPerSecond"), &Out.OrdinaryTicksPerSecond},
        {TEXT("daysPerSeason"), &Out.DaysPerSeason},
        {TEXT("startTickOfDay"), &Out.StartTickOfDay},
        {TEXT("seasonBlendTicks"), &Out.SeasonBlendTicks},
        {TEXT("leafRampTicks"), &Out.LeafRampTicks},
    };
    if (const TCHAR* Fail = ReadIntBindings(Obj, Ints))
    {
        return FString(Fail);
    }
    if (!TryReadIntArrayField(Obj, TEXT("speedMultipliers"), Out.SpeedMultipliers))
    {
        return FString(TEXT("speedMultipliers"));
    }
    if (!TryReadFiniteDoubleField(Obj, TEXT("maxRealDeltaSeconds"), Out.MaxRealDeltaSeconds))
    {
        return FString(TEXT("maxRealDeltaSeconds"));
    }
    return Out.Validate();
}

TOptional<FString> ParseWeatherConfig(const TSharedPtr<FJsonObject>& Obj, Murim::FWeatherConfig& Out)
{
    const FIntBinding Ints[] = {
        {TEXT("spellsPerSeason"), &Out.SpellsPerSeason},
        {TEXT("minSpellTicks"), &Out.MinSpellTicks},
        {TEXT("spellUnitTicks"), &Out.SpellUnitTicks},
        {TEXT("transitionTicks"), &Out.TransitionTicks},
        {TEXT("wetGainPerStep"), &Out.WetGainPerStep},
        {TEXT("wetFromMeltPerStep"), &Out.WetFromMeltPerStep},
        {TEXT("dryPerStep"), &Out.DryPerStep},
        {TEXT("snowGainPerStep"), &Out.SnowGainPerStep},
        {TEXT("snowMeltWinterPerStep"), &Out.SnowMeltWinterPerStep},
        {TEXT("snowMeltOtherPerStep"), &Out.SnowMeltOtherPerStep},
        {TEXT("snowMeltRainPerStep"), &Out.SnowMeltRainPerStep},
    };
    if (const TCHAR* Fail = ReadIntBindings(Obj, Ints))
    {
        return FString(Fail);
    }
    const FIntArrayBinding Bags[] = {
        {TEXT("bagSpring"), &Out.BagSpring},
        {TEXT("bagSummer"), &Out.BagSummer},
        {TEXT("bagAutumn"), &Out.BagAutumn},
        {TEXT("bagWinter"), &Out.BagWinter},
    };
    if (const TCHAR* Fail = ReadIntArrayBindings(Obj, Bags))
    {
        return FString(Fail);
    }
    return Out.Validate();
}

TOptional<FString> ParseCameraConfig(const TSharedPtr<FJsonObject>& Obj, FMurimCameraConfig& Out)
{
    const FDoubleBinding Doubles[] = {
        {TEXT("boundsHalfLengthCm"), &Out.BoundsHalfLengthCm},
        {TEXT("boundsHalfWidthCm"), &Out.BoundsHalfWidthCm},
        {TEXT("edgeEaseStart"), &Out.EdgeEaseStart},
        {TEXT("armMinCm"), &Out.ArmMinCm},
        {TEXT("armHomeCm"), &Out.ArmHomeCm},
        {TEXT("armMaxCm"), &Out.ArmMaxCm},
        {TEXT("zoomStepFactor"), &Out.ZoomStepFactor},
        {TEXT("zoomTimeConstantS"), &Out.ZoomTimeConstantS},
        {TEXT("autoPitchNearDeg"), &Out.AutoPitchNearDeg},
        {TEXT("autoPitchFarDeg"), &Out.AutoPitchFarDeg},
        {TEXT("pitchMinDeg"), &Out.PitchMinDeg},
        {TEXT("pitchMaxDeg"), &Out.PitchMaxDeg},
        {TEXT("tiltDegPerCount"), &Out.TiltDegPerCount},
        {TEXT("yawDegPerCount"), &Out.YawDegPerCount},
        {TEXT("yawKeyDegPerS"), &Out.YawKeyDegPerS},
        {TEXT("panSpeedPerArm"), &Out.PanSpeedPerArm},
        {TEXT("panFastMultiplier"), &Out.PanFastMultiplier},
        {TEXT("moveTimeConstantS"), &Out.MoveTimeConstantS},
        {TEXT("homeGlideS"), &Out.HomeGlideS},
        {TEXT("horizontalFovDeg"), &Out.HorizontalFovDeg},
        {TEXT("treetopClearanceCm"), &Out.TreetopClearanceCm},
        {TEXT("floorSweepRadiusCm"), &Out.FloorSweepRadiusCm},
        {TEXT("fadeInnerCm"), &Out.FadeInnerCm},
        {TEXT("fadeOuterCm"), &Out.FadeOuterCm},
        {TEXT("fadeMinOpacity"), &Out.FadeMinOpacity},
    };
    if (const TCHAR* Fail = ReadDoubleBindings(Obj, Doubles))
    {
        return FString(Fail);
    }
    const FIntBinding Ints[] = {
        {TEXT("tiltDragSign"), &Out.TiltDragSign},
        {TEXT("edgePanZonePx"), &Out.EdgePanZonePx},
    };
    if (const TCHAR* Fail = ReadIntBindings(Obj, Ints))
    {
        return FString(Fail);
    }
    const TSharedPtr<FJsonValue> FocusVal = Obj->TryGetField(TEXT("homeFocusCm"));
    if (!FocusVal.IsValid() || FocusVal->Type != EJson::Array || FocusVal->AsArray().Num() != 2 ||
        !TryReadFiniteDoubleValue(FocusVal->AsArray()[0], Out.HomeFocusCm.X) ||
        !TryReadFiniteDoubleValue(FocusVal->AsArray()[1], Out.HomeFocusCm.Y))
    {
        return FString(TEXT("homeFocusCm"));
    }
    return Out.Validate();
}

TSharedPtr<FJsonObject> GetObjectField(const TSharedPtr<FJsonObject>& Parent, const TCHAR* Name)
{
    const TSharedPtr<FJsonValue> Field = Parent.IsValid() ? Parent->TryGetField(Name) : nullptr;
    return (Field.IsValid() && Field->Type == EJson::Object) ? Field->AsObject() : nullptr;
}

TOptional<FString> ParseLookMoods(const TSharedPtr<FJsonObject>& RootObj, FMurimLookConfig& Out)
{
    const TSharedPtr<FJsonObject> MoodsObj = GetObjectField(RootObj, TEXT("moods"));
    if (!MoodsObj.IsValid())
    {
        return FString(TEXT("moods"));
    }
    static const TCHAR* const MoodKeys[Murim::NumSeasons][FMurimLookConfig::NumDayPhases] = {
        {TEXT("Spring_Dawn"), TEXT("Spring_Day"), TEXT("Spring_Dusk"), TEXT("Spring_Night")},
        {TEXT("Summer_Dawn"), TEXT("Summer_Day"), TEXT("Summer_Dusk"), TEXT("Summer_Night")},
        {TEXT("Autumn_Dawn"), TEXT("Autumn_Day"), TEXT("Autumn_Dusk"), TEXT("Autumn_Night")},
        {TEXT("Winter_Dawn"), TEXT("Winter_Day"), TEXT("Winter_Dusk"), TEXT("Winter_Night")},
    };
    for (int32 Season = 0; Season < Murim::NumSeasons; ++Season)
    {
        for (int32 Phase = 0; Phase < FMurimLookConfig::NumDayPhases; ++Phase)
        {
            const TSharedPtr<FJsonObject> EntryObj = GetObjectField(MoodsObj, MoodKeys[Season][Phase]);
            if (!EntryObj.IsValid())
            {
                return FString(TEXT("moods"));
            }
            FMurimMoodEntry& Entry = Out.Moods[Season][Phase];
            const FFloatBinding Fields[] = {
                {TEXT("keyLux"), &Entry.KeyLux},
                {TEXT("keyTempK"), &Entry.KeyTempK},
                {TEXT("fogDensity"), &Entry.FogDensity},
                {TEXT("saturation"), &Entry.Saturation},
                {TEXT("exposureBias"), &Entry.ExposureBias},
            };
            if (const TCHAR* Fail = ReadFloatBindings(EntryObj, Fields))
            {
                return FString(Fail);
            }
        }
    }
    return {};
}

TOptional<FString> ParseLookModifiersAndMotion(const TSharedPtr<FJsonObject>& RootObj, FMurimLookConfig& Out)
{
    const TSharedPtr<FJsonObject> ModsObj = GetObjectField(RootObj, TEXT("weatherModifiers"));
    if (!ModsObj.IsValid())
    {
        return FString(TEXT("weatherModifiers"));
    }
    static const TCHAR* const ModKeys[FMurimLookConfig::NumWeatherModifiers] = {
        TEXT("Overcast"),
        TEXT("Rain"),
        TEXT("Mist"),
        TEXT("Snow"),
    };
    for (int32 Idx = 0; Idx < FMurimLookConfig::NumWeatherModifiers; ++Idx)
    {
        const TSharedPtr<FJsonObject> EntryObj = GetObjectField(ModsObj, ModKeys[Idx]);
        if (!EntryObj.IsValid())
        {
            return FString(TEXT("weatherModifiers"));
        }
        FMurimWeatherModifier& Mod = Out.WeatherModifiers[Idx];
        const FFloatBinding Fields[] = {
            {TEXT("keyLuxScale"), &Mod.KeyLuxScale},
            {TEXT("fogDensityAdd"), &Mod.FogDensityAdd},
            {TEXT("saturationScale"), &Mod.SaturationScale},
            {TEXT("exposureBiasAdd"), &Mod.ExposureBiasAdd},
        };
        if (const TCHAR* Fail = ReadFloatBindings(EntryObj, Fields))
        {
            return FString(Fail);
        }
    }
    const TSharedPtr<FJsonObject> MotionObj = GetObjectField(RootObj, TEXT("motion"));
    if (!MotionObj.IsValid())
    {
        return FString(TEXT("motion"));
    }
    const FFloatBinding MotionFields[] = {
        {TEXT("cloudDriftCmPerS"), &Out.Motion.CloudDriftCmPerS},
        {TEXT("riverFlowCmPerS"), &Out.Motion.RiverFlowCmPerS},
        {TEXT("streamFlowCmPerS"), &Out.Motion.StreamFlowCmPerS},
        {TEXT("treeSwayMaxCm"), &Out.Motion.TreeSwayMaxCm},
        {TEXT("treeSwayPeriodS"), &Out.Motion.TreeSwayPeriodS},
        {TEXT("grassSwayMaxCm"), &Out.Motion.GrassSwayMaxCm},
        {TEXT("gustWavelengthCm"), &Out.Motion.GustWavelengthCm},
        {TEXT("gustSpeedCmPerS"), &Out.Motion.GustSpeedCmPerS},
        {TEXT("gustBrightness"), &Out.Motion.GustBrightness},
    };
    if (const TCHAR* Fail = ReadFloatBindings(MotionObj, MotionFields))
    {
        return FString(Fail);
    }
    return {};
}

TOptional<FString> ParseLookConfig(const TSharedPtr<FJsonObject>& Obj, FMurimLookConfig& Out)
{
    const FFloatBinding TopFields[] = {
        {TEXT("sunPeakElevationDeg"), &Out.SunPeakElevationDeg},
        {TEXT("moonPeakElevationDeg"), &Out.MoonPeakElevationDeg},
        {TEXT("autoExposureMinEv"), &Out.AutoExposureMinEv},
        {TEXT("autoExposureMaxEv"), &Out.AutoExposureMaxEv},
    };
    if (const TCHAR* Fail = ReadFloatBindings(Obj, TopFields))
    {
        return FString(Fail);
    }
    if (const TOptional<FString> MoodFail = ParseLookMoods(Obj, Out))
    {
        return MoodFail;
    }
    if (const TOptional<FString> ModFail = ParseLookModifiersAndMotion(Obj, Out))
    {
        return ModFail;
    }
    return Out.Validate();
}

template <typename TConfig, typename TParserFn>
TConfig LoadSingleConfig(const FString& ContentDir, const TCHAR* FileName, TParserFn&& ParseFn, int32& WarningCount,
                         bool* OutFellBack = nullptr)
{
    TSharedPtr<FJsonObject> RootObj;
    if (!LoadValidatedJsonObject(ContentDir, FileName, RootObj, WarningCount))
    {
        if (OutFellBack)
        {
            *OutFellBack = true;
        }
        return TConfig();
    }
    TConfig Candidate;
    if (const TOptional<FString> FailField = ParseFn(RootObj, Candidate))
    {
        LogConfigFallback(FileName, **FailField, WarningCount);
        if (OutFellBack)
        {
            *OutFellBack = true;
        }
        return TConfig();
    }
    if (OutFellBack)
    {
        *OutFellBack = false;
    }
    return Candidate;
}
} // namespace

FMurimLoadedConfigs FMurimConfigLoader::LoadAll(const FString& ContentDir)
{
    FMurimLoadedConfigs Result;
    bool bWeatherFellBack = false;
    Result.Clock =
        LoadSingleConfig<Murim::FClockConfig>(ContentDir, TEXT("clock.json"), ParseClockConfig, Result.WarningCount);
    Result.Weather = LoadSingleConfig<Murim::FWeatherConfig>(ContentDir, TEXT("weather.json"), ParseWeatherConfig,
                                                             Result.WarningCount, &bWeatherFellBack);
    if (const TOptional<FString> CrossFail = Murim::ValidateClockWeatherCrossRules(Result.Clock, Result.Weather))
    {
        if (!bWeatherFellBack)
        {
            Result.Weather = Murim::FWeatherConfig();
            LogConfigFallback(TEXT("weather.json"), **CrossFail, Result.WarningCount);
        }
        if (const TOptional<FString> RetryFail = Murim::ValidateClockWeatherCrossRules(Result.Clock, Result.Weather))
        {
            Result.Clock = Murim::FClockConfig();
            LogConfigFallback(TEXT("clock.json"), **RetryFail, Result.WarningCount);
        }
    }
    Result.Camera =
        LoadSingleConfig<FMurimCameraConfig>(ContentDir, TEXT("camera.json"), ParseCameraConfig, Result.WarningCount);
    Result.Look = LoadLookConfig(ContentDir, &Result.WarningCount);
    return Result;
}

FMurimLookConfig FMurimConfigLoader::LoadLookConfig(const FString& ContentDir, int32* OutWarningCount)
{
    int32 LocalWarnings = 0;
    int32& Counter = OutWarningCount ? *OutWarningCount : LocalWarnings;
    return LoadSingleConfig<FMurimLookConfig>(ContentDir, TEXT("look.json"), ParseLookConfig, Counter);
}
