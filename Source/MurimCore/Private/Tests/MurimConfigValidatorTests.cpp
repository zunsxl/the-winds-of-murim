#include "Misc/AutomationTest.h"
#include "MurimConfigValidator.h"
#include <limits>

namespace
{
constexpr EAutomationTestFlags GMurimConfigTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
}

// T-CORE-10: MurimConfigValidator rejects invalid schemaVersion, NaN/Inf, bad Markov rows, and out-of-range values.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimConfigT10Test, "MurimCore.Config.T_CORE_10_ValidatorAndFallbacks",
                                 GMurimConfigTestFlags)

bool FMurimConfigT10Test::RunTest(const FString& Parameters)
{
	// Valid custom config preserves exact values
	FMurimClockConfig ValidClock;
	ValidClock.DaysPerSeason = 8;
	ValidClock.InitialDayOfSeason = 2;
	const FMurimConfigValidationResult ValidResult = MurimConfigValidator::ValidateClockConfig(ValidClock);
	TestTrue(TEXT("T-CORE-10 Valid clock accepted"), ValidResult.bValid);
	TestEqual(TEXT("T-CORE-10 Custom DaysPerSeason preserved"), ValidClock.DaysPerSeason, 8);

	// Wrong schemaVersion = 99 falls back to defaults
	FMurimCameraConfig BadSchemaCam;
	BadSchemaCam.SchemaVersion = 99;
	BadSchemaCam.HomeZoomCm = 12345.0;
	const FMurimConfigValidationResult SchemaResult = MurimConfigValidator::ValidateCameraConfig(BadSchemaCam);
	TestFalse(TEXT("T-CORE-10 Wrong schemaVersion rejected"), SchemaResult.bValid);
	TestEqual(TEXT("T-CORE-10 Camera schema fallback resets HomeZoom"), BadSchemaCam.HomeZoomCm, 9500.0);

	// NaN / Inf floats fall back to defaults
	FMurimValleyBoundsConfig NanBounds;
	NanBounds.SoftClampMarginCm = std::numeric_limits<double>::quiet_NaN();
	const FMurimConfigValidationResult NanResult = MurimConfigValidator::ValidateValleyBounds(NanBounds);
	TestFalse(TEXT("T-CORE-10 NaN bounds rejected"), NanResult.bValid);
	TestEqual(TEXT("T-CORE-10 NaN bounds fallback resets margin"), NanBounds.SoftClampMarginCm, 5000.0);

	FMurimCameraConfig InfCam;
	InfCam.MaxZoomCm = std::numeric_limits<double>::infinity();
	const FMurimConfigValidationResult InfResult = MurimConfigValidator::ValidateCameraConfig(InfCam);
	TestFalse(TEXT("T-CORE-10 Inf camera rejected"), InfResult.bValid);
	TestEqual(TEXT("T-CORE-10 Inf camera fallback resets MaxZoom"), InfCam.MaxZoomCm, 32000.0);

	// Invalid Markov row sum fails and resets to defaults
	FMurimWeatherConfig BadMarkov;
	BadMarkov.MarkovTransitions[0][0][0] = 0.90; // Row sum = 1.50
	const FMurimConfigValidationResult MarkovResult = MurimConfigValidator::ValidateWeatherConfig(BadMarkov);
	TestFalse(TEXT("T-CORE-10 Invalid Markov row sum rejected"), MarkovResult.bValid);
	TestEqual(TEXT("T-CORE-10 Bad Markov fallback restores 0.40"), BadMarkov.MarkovTransitions[0][0][0], 0.40);

	// Invalid bareness/blossom curve bounds fail and reset to defaults (prevents divide-by-zero)
	FMurimWeatherConfig BadSeasonCurve;
	BadSeasonCurve.BarenessSpringRecoverDays = 0.0;
	const FMurimConfigValidationResult CurveResult = MurimConfigValidator::ValidateWeatherConfig(BadSeasonCurve);
	TestFalse(TEXT("T-CORE-10 Zero BarenessSpringRecoverDays rejected"), CurveResult.bValid);
	TestEqual(TEXT("T-CORE-10 Bad curve fallback restores 1.0"), BadSeasonCurve.BarenessSpringRecoverDays, 1.0);

	// Out-of-range value fails and resets to defaults
	FMurimValleyBoundsConfig BadRangeBounds;
	BadRangeBounds.PlayableMaxXCm = 200000.0; // Exceeds LandscapeHalfExtentCm (126000)
	const FMurimConfigValidationResult RangeResult = MurimConfigValidator::ValidateValleyBounds(BadRangeBounds);
	TestFalse(TEXT("T-CORE-10 Out-of-range bounds rejected"), RangeResult.bValid);
	TestEqual(TEXT("T-CORE-10 Out-of-range bounds fallback restores 70000"), BadRangeBounds.PlayableMaxXCm, 70000.0);

	// Valid additive v0.1.1 WeatherConfig puddle/slew/gust fields are preserved
	FMurimWeatherConfig ValidV011Weather;
	ValidV011Weather.PuddleGainRainPerTick = 0.0045;
	ValidV011Weather.MorningMistSlewPerTick = 0.025;
	ValidV011Weather.WindGustWaveScale = 0.80;
	const FMurimConfigValidationResult ValidWeatherResult = MurimConfigValidator::ValidateWeatherConfig(ValidV011Weather);
	TestTrue(TEXT("T-CORE-10 Valid v0.1.1 WeatherConfig accepted"), ValidWeatherResult.bValid);
	TestEqual(TEXT("T-CORE-10 Custom PuddleGainRainPerTick preserved"), ValidV011Weather.PuddleGainRainPerTick, 0.0045);
	TestEqual(TEXT("T-CORE-10 Custom MorningMistSlewPerTick preserved"), ValidV011Weather.MorningMistSlewPerTick, 0.025);
	TestEqual(TEXT("T-CORE-10 Custom WindGustWaveScale preserved"), ValidV011Weather.WindGustWaveScale, 0.80);

	// Out-of-range or non-finite v0.1.1 puddle/slew/gust tunables fail and fall back to compiled defaults
	FMurimWeatherConfig BadPuddleWeather;
	BadPuddleWeather.PuddleMinWetness = -0.1;
	const FMurimConfigValidationResult BadPuddleResult = MurimConfigValidator::ValidateWeatherConfig(BadPuddleWeather);
	TestFalse(TEXT("T-CORE-10 Negative PuddleMinWetness rejected"), BadPuddleResult.bValid);
	TestEqual(TEXT("T-CORE-10 Negative PuddleMinWetness fallback"), BadPuddleWeather.PuddleMinWetness, 0.25);

	FMurimWeatherConfig BadSlewWeather;
	BadSlewWeather.MorningMistSlewPerTick = 0.0;
	const FMurimConfigValidationResult BadSlewResult = MurimConfigValidator::ValidateWeatherConfig(BadSlewWeather);
	TestFalse(TEXT("T-CORE-10 Zero MorningMistSlewPerTick rejected"), BadSlewResult.bValid);
	TestEqual(TEXT("T-CORE-10 Zero MorningMistSlewPerTick fallback"), BadSlewWeather.MorningMistSlewPerTick, 0.020);

	FMurimWeatherConfig BadGustWeather;
	BadGustWeather.WindGustWaveScale = 12.0;
	const FMurimConfigValidationResult BadGustResult = MurimConfigValidator::ValidateWeatherConfig(BadGustWeather);
	TestFalse(TEXT("T-CORE-10 Out-of-range WindGustWaveScale rejected"), BadGustResult.bValid);
	TestEqual(TEXT("T-CORE-10 Out-of-range WindGustWaveScale fallback"), BadGustWeather.WindGustWaveScale, 0.70);

	FMurimWeatherConfig NanAmbientWeather;
	NanAmbientWeather.AmbientSlewPerTick = std::numeric_limits<double>::quiet_NaN();
	const FMurimConfigValidationResult NanAmbientResult = MurimConfigValidator::ValidateWeatherConfig(NanAmbientWeather);
	TestFalse(TEXT("T-CORE-10 NaN AmbientSlewPerTick rejected"), NanAmbientResult.bValid);
	TestEqual(TEXT("T-CORE-10 NaN AmbientSlewPerTick fallback"), NanAmbientWeather.AmbientSlewPerTick, 0.025);

	// Valid and invalid v0.1.4 CameraConfig damping/control fields
	FMurimCameraConfig ValidV014Cam;
	ValidV014Cam.PanAccelTauSec = 0.08;
	ValidV014Cam.FocusGlideDurationSec = 0.50;
	const FMurimConfigValidationResult ValidCamRes = MurimConfigValidator::ValidateCameraConfig(ValidV014Cam);
	TestTrue(TEXT("T-CORE-10 Valid v0.1.4 CameraConfig accepted"), ValidCamRes.bValid);
	TestEqual(TEXT("T-CORE-10 Custom PanAccelTauSec preserved"), ValidV014Cam.PanAccelTauSec, 0.08);

	FMurimCameraConfig BadV014Cam;
	BadV014Cam.DragReleaseGlideScale = 5.0;
	const FMurimConfigValidationResult BadCamRes = MurimConfigValidator::ValidateCameraConfig(BadV014Cam);
	TestFalse(TEXT("T-CORE-10 Out-of-range DragReleaseGlideScale rejected"), BadCamRes.bValid);
	TestEqual(TEXT("T-CORE-10 Out-of-range DragReleaseGlideScale fallback"), BadV014Cam.DragReleaseGlideScale, 0.45);

	// Valid and invalid v0.1.5 solarLateralTiltBase & solarLateralTiltSeasonDelta (PD-04)
	FMurimWeatherConfig ValidSolarWeather;
	ValidSolarWeather.SolarLateralTiltBase = 0.68;
	ValidSolarWeather.SolarLateralTiltSeasonDelta = -0.14;
	const FMurimConfigValidationResult ValidSolarRes = MurimConfigValidator::ValidateWeatherConfig(ValidSolarWeather);
	TestTrue(TEXT("T-CORE-10 Valid v0.1.5 solar tilt tunables accepted"), ValidSolarRes.bValid);
	TestEqual(TEXT("T-CORE-10 Custom SolarLateralTiltBase preserved"), ValidSolarWeather.SolarLateralTiltBase, 0.68);
	TestEqual(TEXT("T-CORE-10 Custom SolarLateralTiltSeasonDelta preserved"), ValidSolarWeather.SolarLateralTiltSeasonDelta, -0.14);

	FMurimWeatherConfig BadTiltBaseWeather;
	BadTiltBaseWeather.SolarLateralTiltBase = 0.15;
	const FMurimConfigValidationResult BadTiltBaseRes = MurimConfigValidator::ValidateWeatherConfig(BadTiltBaseWeather);
	TestFalse(TEXT("T-CORE-10 Out-of-range SolarLateralTiltBase rejected"), BadTiltBaseRes.bValid);
	TestEqual(TEXT("T-CORE-10 SolarLateralTiltBase fallback restores 0.72"), BadTiltBaseWeather.SolarLateralTiltBase, 0.72);

	FMurimWeatherConfig BadTiltDeltaWeather;
	BadTiltDeltaWeather.SolarLateralTiltSeasonDelta = 0.50;
	const FMurimConfigValidationResult BadTiltDeltaRes = MurimConfigValidator::ValidateWeatherConfig(BadTiltDeltaWeather);
	TestFalse(TEXT("T-CORE-10 Out-of-range SolarLateralTiltSeasonDelta rejected"), BadTiltDeltaRes.bValid);
	TestEqual(TEXT("T-CORE-10 SolarLateralTiltSeasonDelta fallback restores -0.10"), BadTiltDeltaWeather.SolarLateralTiltSeasonDelta, -0.10);

	return true;
}
