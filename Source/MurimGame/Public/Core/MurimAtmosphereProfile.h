#pragma once

#include "CoreMinimal.h"

struct FMurimMpcParameterSnapshot;

/** Time-of-day weights shared by every lighting driver. The four of them sum to one. */
struct MURIMGAME_API FMurimPhaseWeights
{
	float Day = 0.0f;
	float Dawn = 0.0f;
	float Dusk = 0.0f;
	float Night = 0.0f;
};

/**
 * Every driven lighting, exposure and air value for one moment. Lengths are centimetres, light is in the project's own
 * lux scale (clear noon sun 9.4), and exposure limits are EV100. The defaults are neutral: no indirect boost, no
 * skylight leak and no local contrast compression.
 */
struct MURIMGAME_API FMurimAirState
{
	// Sun
	float SunLux = 9.4f;
	float SunColor[3] = {1.0f, 0.95f, 0.87f};
	float SunSourceAngleDeg = 0.6f;
	float SunMinUp = 0.0f; // Sine of the lowest rendered elevation while the sun is up.
	float SunVolumetric = 1.0f;
	float SunDirect = 1.0f; // Share of the sun that reaches surfaces. The sky keeps all of it, so closed cloud can be 0.
	float SunSpecular = 1.0f; // Share of SunDirect that mirrors. A wide sun behind cloud would lie on wet paving as a gold sheet.
	float SunCloudShadow = 0.3f;
	// Moon
	float MoonLux = 0.0f;
	float MoonColor[3] = {0.55f, 0.68f, 0.95f};
	// Sky light and atmosphere
	float SkyIntensity = 1.0f;
	float SkyColor[3] = {1.0f, 1.0f, 1.0f};
	float SkyIndirect = 1.0f;
	float SkyVolumetric = 1.0f;
	float LowBounce[3] = {0.10f, 0.09f, 0.08f}; // Lower hemisphere on the Low preset, which has no Lumen bounce.
	float LowIndoorSky = 0.16f; // Share of the sky light left inside a building on Low.
	float LowIndoorBias = 0.0f; // Low's own IndoorBias, because its rooms are dimmed instead of traced.
	float LowIndoorTint[3] = {1.0f, 1.0f, 1.0f}; // What timber and plaster would do to that sky light on the way in.
	float LowLampBounce[3] = {0.0f, 0.0f, 0.0f}; // Share of its lamps' light that a room gives back on Low.
	float AerialScale = 1.0f;
	float MieScale = 0.004f;
	// Analytic height fog
	float FogDensity = 0.004f;
	float FogFalloff = 0.05f;
	float FogStartCm = 8000.0f;
	float FogMaxOpacity = 0.9f;
	float FogColor[3] = {0.5f, 0.6f, 0.7f};
	float FogSkyShare = 0.0f; // Sky atmosphere colour added to the fog. Zero avoids a second tint.
	float FogSunColor[3] = {0.0f, 0.0f, 0.0f};
	float FogSunExponent = 8.0f;
	float FogSunStartCm = 6000.0f;
	float LowFogDensity = 0.0f; // Second layer, for mist that lies on the water.
	float LowFogFalloff = 0.5f;
	float LowFogTopCm = 150.0f;
	// Volumetric fog
	float VolumeExtinction = 0.6f;
	float VolumeStartCm = 1500.0f;
	float VolumeDistanceCm = 20000.0f;
	float VolumeAlbedo[3] = {0.8f, 0.85f, 0.9f};
	// Local fog pockets
	float PocketRadial = 0.0f;
	float PocketHeight = 0.0f;
	float PocketAlbedo[3] = {0.8f, 0.86f, 0.92f};
	// Exposure and tone
	float EvMin = -0.5f;
	float EvMax = 3.0f;
	float IndoorEvMin = -3.0f; // Lets the eye open further inside than it may on a sunlit street.
	float EvBias = 0.0f;
	float IndoorBias = 0.0f; // Added while the camera stands inside a building, reached as slowly as an eye adapts.
	float FilmToe = 0.55f;
	float SkyLeak = 0.0f;
	float LocalShadow = 0.8f;
	float LocalHighlight = 0.8f;
	float Saturation = 1.0f;
	// Linear colour correction in the shadow band only. Leave lit paper and sunlit plaster to the light sources.
	float ShadowGain[3] = {1.0f, 1.0f, 1.0f};
	float ShadowLift[3] = {0.0f, 0.0f, 0.0f};
	float Bloom = 0.12f;
};

/**
 * Map-specific lighting response for the two-crossing Shuangjin, read from Content/Data/Crossings/Atmosphere.json.
 * Home Valley, the v0.2.20 inspection city and any load failure keep the drivers in MurimTimeWeatherSubsystem.
 */
struct MURIMGAME_API FMurimAtmosphereProfile
{
	static constexpr int32 PhaseCount = 4;
	static constexpr int32 WeatherCount = 4;

	enum class EPhase : uint8
	{
		Day,
		Dawn,
		Dusk,
		Night
	};
	enum class EWeather : uint8
	{
		Clear,
		Mist,
		Rain,
		Snow
	};

	bool bActive = false;
	/** Share of the day, 0 to 1, over which dawn hands over to day. The valley's eastern hill keeps the sun off the
	    streets until about 07:00, so the city holds its dawn longer than the shared schedule. */
	float MorningStart = 0.28f;
	float MorningEnd = 0.34f;
	FMurimAirState States[PhaseCount][WeatherCount];

	/** Rejects the whole file on an unknown key or an out-of-range value, leaving bActive false. */
	static bool LoadFromFile(const FString& FullPath, FMurimAtmosphereProfile& OutProfile, FString& OutError);

	/** Weighted mean of the sixteen authored states. Allocation free. */
	FMurimAirState Evaluate(const FMurimPhaseWeights& Phase, const FMurimMpcParameterSnapshot& Mpc) const;
};
