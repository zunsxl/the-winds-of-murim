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
	TestEqual(TEXT("T-CORE-10 Inf camera fallback resets MaxZoom"), InfCam.MaxZoomCm, 16000.0);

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

	return true;
}
