#pragma once

#include "Components/LightComponent.h"
#include "CoreMinimal.h"
#include "MurimWeatherSeasonModel.h"

namespace MurimTimeWeatherInternal
{
inline void ApplyUrbanLight(ULightComponent& LightComp, float TargetIntensity, bool bLit, bool bWantShadow)
{
	if (!FMath::IsNearlyEqual(LightComp.Intensity, TargetIntensity, 1e-3f))
	{
		LightComp.SetIntensity(TargetIntensity);
	}
	if (LightComp.IsVisible() != bLit)
	{
		LightComp.SetVisibility(bLit);
	}
	if (static_cast<bool>(LightComp.CastShadows) != bWantShadow)
	{
		LightComp.SetCastShadows(bWantShadow);
	}
}

/** Returns cached lights to their authored intensity and shadow setting. Deduces the subsystem's private entry type. */
template <typename LightEntryType>
inline void RestoreBaseLights(const TArray<LightEntryType>& Lights)
{
	for (const LightEntryType& Entry : Lights)
	{
		if (ULightComponent* Light = Entry.LightComp.Get())
		{
			ApplyUrbanLight(*Light, Entry.BaseIntensity, Light->IsVisible(), Entry.bAllowShadow);
		}
	}
}

struct FTimePhaseWeights
{
	float SunUp = 0.0f;
	float Day = 0.0f;
	float Twilight = 0.0f;
	float Dawn = 0.0f;
	float Dusk = 0.0f;
	float Night = 0.0f;
};

inline float ComputeMistOnlyRate(const FMurimMpcParameterSnapshot& Mpc)
{
	if (Mpc.RainIntensity >= 0.15f || Mpc.SnowIntensity >= 0.15f)
	{
		return 0.0f;
	}
	return FMath::Clamp((Mpc.MistDensity - 0.10f) / 0.75f, 0.0f, 1.0f);
}

inline float ComputeCombinedValleyMistRate(const FMurimMpcParameterSnapshot& Mpc)
{
	return FMath::Max(ComputeMistOnlyRate(Mpc), 0.45f * FMath::Clamp(Mpc.MorningMistWeight, 0.0f, 1.0f));
}

inline FTimePhaseWeights ComputeTimePhaseWeights(float Time01)
{
	FTimePhaseWeights W;
	// Aligned with 43,200-tick boundaries: Dawn [9000,12600), Day [12600,32400), Dusk [32400,36000), Night rest.
	const float DawnRise = FMath::SmoothStep(0.2083333f, 0.2583333f, Time01);
	const float DuskFall = 1.0f - FMath::SmoothStep(0.7833333f, 0.8333333f, Time01);
	W.SunUp = DawnRise * DuskFall;
	W.Night = 1.0f - W.SunUp;

	const float MorningToDay = FMath::SmoothStep(0.28f, 0.34f, Time01);
	const float DayToEvening = 1.0f - FMath::SmoothStep(0.68f, 0.75f, Time01);
	W.Day = MorningToDay * DayToEvening;
	W.Twilight = FMath::Max(0.0f, W.SunUp - W.Day);
	W.Dawn = (Time01 < 0.5f) ? W.Twilight : 0.0f;
	W.Dusk = (Time01 >= 0.5f) ? W.Twilight : 0.0f;
	return W;
}

inline float GetVfxSpawnRateForSlot(int32 SlotIdx, const FMurimMpcParameterSnapshot& Mpc)
{
	switch (SlotIdx)
	{
	case 0:
		return ComputeCombinedValleyMistRate(Mpc);
	case 1:
		return Mpc.RainIntensity;
	case 2:
		return Mpc.SnowIntensity;
	case 3:
		return (FMath::RoundToInt(Mpc.SeasonIndex) == static_cast<int32>(EMurimSeason::Autumn))
		           ? Mpc.AutumnLeafFallActive
		           : 0.0f;
	case 4:
		return Mpc.BlossomPetalWeight;
	case 5:
		return Mpc.SunlitMoteWeight;
	case 6:
		return Mpc.FireflyWeight;
	default:
		return Mpc.WindGustStrength;
	}
}
} // namespace MurimTimeWeatherInternal
