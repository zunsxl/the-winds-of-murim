#include "Core/MurimAtmosphereProfile.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimGameTypes.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"

namespace
{
/** One authored key. Every member of FMurimAirState is a float or a run of three floats. */
struct FAirField
{
	const TCHAR* Key;
	SIZE_T Offset;
	int32 Count;
	double Min;
	double Max;
};

#define MURIM_AIR(Name, Member, Count, Min, Max)                                                                       \
	{                                                                                                                  \
		TEXT(Name), STRUCT_OFFSET(FMurimAirState, Member), Count, Min, Max                                             \
	}

const FAirField AirFields[] = {
    MURIM_AIR("sunLux", SunLux, 1, 0.0f, 40.0f),
    MURIM_AIR("sunColor", SunColor, 3, 0.0f, 2.0f),
    MURIM_AIR("sunSourceAngleDeg", SunSourceAngleDeg, 1, 0.1f, 45.0f),
    MURIM_AIR("sunMinUp", SunMinUp, 1, 0.0f, 0.5f),
    MURIM_AIR("sunVolumetric", SunVolumetric, 1, 0.0f, 10.0f),
    MURIM_AIR("sunDirect", SunDirect, 1, 0.0f, 1.0f),
    MURIM_AIR("sunSpecular", SunSpecular, 1, 0.0f, 1.0f),
    MURIM_AIR("sunCloudShadow", SunCloudShadow, 1, 0.0f, 1.0f),
    MURIM_AIR("moonLux", MoonLux, 1, 0.0f, 4.0f),
    MURIM_AIR("moonColor", MoonColor, 3, 0.0f, 2.0f),
    MURIM_AIR("skyIntensity", SkyIntensity, 1, 0.0f, 12.0f),
    MURIM_AIR("skyColor", SkyColor, 3, 0.0f, 2.0f),
    MURIM_AIR("skyIndirect", SkyIndirect, 1, 0.0f, 4.0f),
    MURIM_AIR("skyVolumetric", SkyVolumetric, 1, 0.0f, 10.0f),
    MURIM_AIR("lowBounce", LowBounce, 3, 0.0f, 1.0f),
    MURIM_AIR("lowIndoorSky", LowIndoorSky, 1, 0.0f, 1.0f),
    MURIM_AIR("lowIndoorBias", LowIndoorBias, 1, 0.0f, 2.0f),
    MURIM_AIR("lowIndoorTint", LowIndoorTint, 3, 0.0f, 2.0f),
    MURIM_AIR("lowLampBounce", LowLampBounce, 3, 0.0f, 1.0f),
    MURIM_AIR("aerialScale", AerialScale, 1, 0.0f, 10.0f),
    MURIM_AIR("mieScale", MieScale, 1, 0.0f, 0.1f),
    MURIM_AIR("fogDensity", FogDensity, 1, 0.0f, 0.5f),
    MURIM_AIR("fogFalloff", FogFalloff, 1, 0.001f, 2.0f),
    MURIM_AIR("fogStartCm", FogStartCm, 1, 0.0f, 100000.0f),
    MURIM_AIR("fogMaxOpacity", FogMaxOpacity, 1, 0.0f, 1.0f),
    MURIM_AIR("fogColor", FogColor, 3, 0.0f, 8.0f),
    MURIM_AIR("fogSkyShare", FogSkyShare, 1, 0.0f, 2.0f),
    MURIM_AIR("fogSunColor", FogSunColor, 3, 0.0f, 8.0f),
    MURIM_AIR("fogSunExponent", FogSunExponent, 1, 2.0f, 64.0f),
    MURIM_AIR("fogSunStartCm", FogSunStartCm, 1, 0.0f, 200000.0f),
    MURIM_AIR("lowFogDensity", LowFogDensity, 1, 0.0f, 2.0f),
    MURIM_AIR("lowFogFalloff", LowFogFalloff, 1, 0.001f, 2.0f),
    MURIM_AIR("lowFogTopCm", LowFogTopCm, 1, -2000.0f, 5000.0f),
    MURIM_AIR("volumeExtinction", VolumeExtinction, 1, 0.0f, 20.0f),
    MURIM_AIR("volumeStartCm", VolumeStartCm, 1, 0.0f, 20000.0f),
    MURIM_AIR("volumeDistanceCm", VolumeDistanceCm, 1, 3000.0f, 100000.0f),
    MURIM_AIR("volumeAlbedo", VolumeAlbedo, 3, 0.0f, 1.0f),
    MURIM_AIR("pocketRadial", PocketRadial, 1, 0.0f, 4.0f),
    MURIM_AIR("pocketHeight", PocketHeight, 1, 0.0f, 4.0f),
    MURIM_AIR("pocketAlbedo", PocketAlbedo, 3, 0.0f, 1.0f),
    MURIM_AIR("evMin", EvMin, 1, -12.0f, 12.0f),
    MURIM_AIR("evMax", EvMax, 1, -12.0f, 12.0f),
    MURIM_AIR("indoorEvMin", IndoorEvMin, 1, -12.0f, 12.0f),
    MURIM_AIR("evBias", EvBias, 1, -4.0f, 4.0f),
    MURIM_AIR("indoorBias", IndoorBias, 1, 0.0f, 2.0f),
    MURIM_AIR("filmToe", FilmToe, 1, 0.0f, 1.0f),
    MURIM_AIR("skyLeak", SkyLeak, 1, 0.0f, 0.1f),
    MURIM_AIR("localShadow", LocalShadow, 1, 0.0f, 1.0f),
    MURIM_AIR("localHighlight", LocalHighlight, 1, 0.0f, 1.0f),
    MURIM_AIR("saturation", Saturation, 1, 0.0f, 2.0f),
    MURIM_AIR("shadowGain", ShadowGain, 3, 0.5f, 1.5f),
    MURIM_AIR("shadowLift", ShadowLift, 3, 0.0, 0.02),
    MURIM_AIR("bloom", Bloom, 1, 0.0f, 2.0f),
};
#undef MURIM_AIR

constexpr int32 AirFloatCount = sizeof(FMurimAirState) / sizeof(float);

const TCHAR* const PhaseKeys[FMurimAtmosphereProfile::PhaseCount] = {TEXT("day"), TEXT("dawn"), TEXT("dusk"),
                                                                     TEXT("night")};
const TCHAR* const WeatherKeys[FMurimAtmosphereProfile::WeatherCount] = {TEXT("clear"), TEXT("mist"), TEXT("rain"),
                                                                         TEXT("snow")};

const FAirField* FindField(const FString& Key)
{
	for (const FAirField& Field : AirFields)
	{
		if (Key.Equals(Field.Key, ESearchCase::CaseSensitive))
		{
			return &Field;
		}
	}
	return nullptr;
}

bool ReadChannel(const TSharedPtr<FJsonValue>& Value, const FAirField& Field, float& Out)
{
	double Number = 0.0;
	if (!Value.IsValid() || Value->Type != EJson::Number || !Value->TryGetNumber(Number) || !FMath::IsFinite(Number) ||
	    Number < Field.Min || Number > Field.Max)
	{
		return false;
	}
	Out = static_cast<float>(Number);
	return true;
}

bool ApplyBlock(const FJsonObject& Block, const FString& Label, FMurimAirState& State, FString& OutError)
{
	for (const auto& Pair : Block.Values)
	{
		const FString Key(Pair.Key);
		const FAirField* Field = FindField(Key);
		float* Target = Field ? reinterpret_cast<float*>(reinterpret_cast<uint8*>(&State) + Field->Offset) : nullptr;
		bool bOk = Target != nullptr;
		if (bOk && Field->Count == 1)
		{
			bOk = ReadChannel(Pair.Value, *Field, *Target);
		}
		else if (bOk)
		{
			const TArray<TSharedPtr<FJsonValue>>* Channels = nullptr;
			bOk = Pair.Value.IsValid() && Pair.Value->TryGetArray(Channels) && Channels->Num() == Field->Count;
			for (int32 Idx = 0; bOk && Idx < Field->Count; ++Idx)
			{
				bOk = ReadChannel((*Channels)[Idx], *Field, Target[Idx]);
			}
		}
		if (!bOk)
		{
			OutError = FString::Printf(TEXT("%s.%s is unknown or out of range"), *Label, *Key);
			return false;
		}
	}
	return true;
}

bool IsKnownBlock(const FString& Name)
{
	if (Name == TEXT("base"))
	{
		return true;
	}
	for (const TCHAR* Phase : PhaseKeys)
	{
		for (const TCHAR* Weather : WeatherKeys)
		{
			if (Name == Phase || Name == Weather || Name == FString::Printf(TEXT("%s.%s"), Phase, Weather))
			{
				return true;
			}
		}
	}
	return false;
}

/** The file is taken whole or not at all, so every key and state has to be known before any value is read. */
bool CheckLayout(const FJsonObject& Root, const TSharedPtr<FJsonObject>*& OutBlocks, FString& OutError)
{
	double Schema = 0.0;
	if (!Root.TryGetNumberField(TEXT("schemaVersion"), Schema) || Schema != 1.0 ||
	    !Root.TryGetObjectField(TEXT("states"), OutBlocks) || !OutBlocks->IsValid())
	{
		OutError = TEXT("missing schemaVersion 1 or states");
		return false;
	}
	for (const auto& Pair : Root.Values)
	{
		const FString Key(Pair.Key);
		if (Key != TEXT("schemaVersion") && Key != TEXT("morning") && Key != TEXT("states"))
		{
			OutError = FString::Printf(TEXT("unknown key %s"), *Key);
			return false;
		}
	}
	for (const auto& Pair : (*OutBlocks)->Values)
	{
		if (!IsKnownBlock(FString(Pair.Key)) || !Pair.Value.IsValid() || Pair.Value->Type != EJson::Object)
		{
			OutError = FString::Printf(TEXT("state %s is unknown or not an object"), *FString(Pair.Key));
			return false;
		}
	}
	if (!(*OutBlocks)->HasField(TEXT("base")))
	{
		OutError = TEXT("missing base state");
		return false;
	}
	return true;
}

/** Optional: the share of the day over which dawn gives way to full daylight. */
bool ReadMorning(const FJsonObject& Root, FMurimAtmosphereProfile& Profile, FString& OutError)
{
	if (!Root.HasField(TEXT("morning")))
	{
		return true;
	}
	const TArray<TSharedPtr<FJsonValue>>* Morning = nullptr;
	double Start = 0.0;
	double End = 0.0;
	if (!Root.TryGetArrayField(TEXT("morning"), Morning) || Morning->Num() != 2 ||
	    !(*Morning)[0]->TryGetNumber(Start) || !(*Morning)[1]->TryGetNumber(End) || Start < 0.26 || End <= Start ||
	    End > 0.45)
	{
		OutError = TEXT("morning must be two rising day shares between 0.26 and 0.45");
		return false;
	}
	Profile.MorningStart = static_cast<float>(Start);
	Profile.MorningEnd = static_cast<float>(End);
	return true;
}
} // namespace

bool FMurimAtmosphereProfile::LoadFromFile(const FString& FullPath, FMurimAtmosphereProfile& OutProfile,
                                           FString& OutError)
{
	OutProfile = FMurimAtmosphereProfile{};
	TSharedPtr<FJsonObject> Root;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(FullPath, TEXT("Atmosphere.json"), Root, OutError))
	{
		return false;
	}
	const TSharedPtr<FJsonObject>* Blocks = nullptr;
	FMurimAtmosphereProfile Parsed;
	if (!CheckLayout(*Root, Blocks, OutError) || !ReadMorning(*Root, Parsed, OutError))
	{
		return false;
	}
	// Later blocks override earlier ones: base, then the hour, then the weather, then the exact pair.
	for (int32 Phase = 0; Phase < PhaseCount; ++Phase)
	{
		for (int32 Weather = 0; Weather < WeatherCount; ++Weather)
		{
			const FString Layers[] = {TEXT("base"), PhaseKeys[Phase], WeatherKeys[Weather],
			                          FString::Printf(TEXT("%s.%s"), PhaseKeys[Phase], WeatherKeys[Weather])};
			FMurimAirState& State = Parsed.States[Phase][Weather];
			for (const FString& Layer : Layers)
			{
				const TSharedPtr<FJsonObject>* Block = nullptr;
				if ((*Blocks)->TryGetObjectField(Layer, Block) && !ApplyBlock(**Block, Layer, State, OutError))
				{
					return false;
				}
			}
			if (State.EvMin > State.EvMax)
			{
				OutError = FString::Printf(TEXT("%s has evMin above evMax"), *Layers[3]);
				return false;
			}
		}
	}
	Parsed.bActive = true;
	OutProfile = Parsed;
	return true;
}

FMurimAirState FMurimAtmosphereProfile::Evaluate(const FMurimPhaseWeights& Phase,
                                                 const FMurimMpcParameterSnapshot& Mpc) const
{
	const float Rain = FMath::Clamp(Mpc.RainIntensity, 0.0f, 1.0f);
	const float Snow = FMath::Clamp(Mpc.SnowIntensity, 0.0f, 1.0f);
	const float Fall = FMath::Min(Rain + Snow, 1.0f);
	const float PerFall = (Rain + Snow > 1.0f) ? 1.0f / (Rain + Snow) : 1.0f;
	const float Cover = FMath::Clamp((Mpc.CloudCoverage - 0.15f) / 0.85f, 0.0f, 1.0f);
	const float WeatherWeights[WeatherCount] = {(1.0f - Fall) * (1.0f - Cover), (1.0f - Fall) * Cover, Rain * PerFall,
	                                            Snow * PerFall};
	const float PhaseWeights[PhaseCount] = {Phase.Day, Phase.Dawn, Phase.Dusk, Phase.Night};

	FMurimAirState Out;
	float* Sum = reinterpret_cast<float*>(&Out);
	FMemory::Memzero(Sum, sizeof(Out));
	for (int32 P = 0; P < PhaseCount; ++P)
	{
		for (int32 W = 0; W < WeatherCount; ++W)
		{
			const float Weight = PhaseWeights[P] * WeatherWeights[W];
			if (Weight > 0.0f)
			{
				const float* Source = reinterpret_cast<const float*>(&States[P][W]);
				for (int32 Idx = 0; Idx < AirFloatCount; ++Idx)
				{
					Sum[Idx] += Source[Idx] * Weight;
				}
			}
		}
	}
	return Out;
}
