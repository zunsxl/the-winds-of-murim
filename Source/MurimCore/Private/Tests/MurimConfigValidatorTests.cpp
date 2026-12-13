#include "Misc/AutomationTest.h"
#include "MurimConfigValidator.h"
#include <limits>

namespace
{
constexpr EAutomationTestFlags GMurimConfigTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
}

// T-CORE-10: MurimConfigValidator rejects NaN/Inf, negative, inverted bounds, and invalid schemaVersion across all v0.2.0 POD configs.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimConfigT10Test, "MurimCore.Config.T_CORE_10_ValidatorAndFallbacks",
                                 GMurimConfigTestFlags)

bool FMurimConfigT10Test::RunTest(const FString& Parameters)
{
	// 1. Valid ClockConfig preserves custom values; invalid schemaVersion resets
	FMurimClockConfig ValidClock;
	ValidClock.DaysPerSeason = 8;
	ValidClock.InitialDayOfSeason = 2;
	TestTrue(TEXT("T-CORE-10 Valid clock accepted"), MurimConfigValidator::ValidateClockConfig(ValidClock).bValid);
	TestEqual(TEXT("T-CORE-10 Custom DaysPerSeason preserved"), ValidClock.DaysPerSeason, 8);

	FMurimClockConfig BadSchemaClock;
	BadSchemaClock.SchemaVersion = 99;
	BadSchemaClock.TicksPerGameDay = 1000;
	TestFalse(TEXT("T-CORE-10 Bad ClockConfig schemaVersion rejected"),
	          MurimConfigValidator::ValidateClockConfig(BadSchemaClock).bValid);
	TestEqual(TEXT("T-CORE-10 Clock fallback resets TicksPerGameDay == 43200"), BadSchemaClock.TicksPerGameDay, 43200);

	// 2. ShuangjinBounds NaN & inverted bounds
	FMurimShuangjinBoundsConfig NanBounds;
	NanBounds.SoftClampMarginCm = std::numeric_limits<double>::quiet_NaN();
	TestFalse(TEXT("T-CORE-10 NaN ShuangjinBounds rejected"),
	          MurimConfigValidator::ValidateShuangjinBounds(NanBounds).bValid);
	TestEqual(TEXT("T-CORE-10 NaN bounds fallback resets margin == 800"), NanBounds.SoftClampMarginCm, 800.0);

	FMurimShuangjinBoundsConfig InvertedBounds;
	InvertedBounds.PlayableMaxXCm = -30000.0; // < PlayableMinXCm (-25500)
	TestFalse(TEXT("T-CORE-10 Inverted ShuangjinBounds rejected"),
	          MurimConfigValidator::ValidateShuangjinBounds(InvertedBounds).bValid);
	TestEqual(TEXT("T-CORE-10 Inverted bounds fallback resets PlayableMaxXCm == 23500"), InvertedBounds.PlayableMaxXCm,
	          23500.0);

	// 3. GhostCameraConfig Inf, negative & inverted bounds
	FMurimGhostCameraConfig InfCam;
	InfCam.MaxSessionSpeedCmPerSec = std::numeric_limits<double>::infinity();
	TestFalse(TEXT("T-CORE-10 Inf GhostCameraConfig rejected"),
	          MurimConfigValidator::ValidateGhostCameraConfig(InfCam).bValid);
	TestEqual(TEXT("T-CORE-10 Inf GhostCamera fallback resets MaxSessionSpeed == 3600"),
	          InfCam.MaxSessionSpeedCmPerSec, 3600.0);

	FMurimGhostCameraConfig NegCam;
	NegCam.CollisionSphereRadiusCm = -5.0;
	TestFalse(TEXT("T-CORE-10 Negative CollisionSphereRadiusCm rejected"),
	          MurimConfigValidator::ValidateGhostCameraConfig(NegCam).bValid);
	TestEqual(TEXT("T-CORE-10 Negative radius fallback resets 28.0"), NegCam.CollisionSphereRadiusCm, 28.0);

	// 4. WeatherConfig Markov, 1/18 slew bounds & NaN rejection
	FMurimWeatherConfig ValidWeather;
	TestTrue(TEXT("T-CORE-10 Default 1/18-rescaled WeatherConfig accepted"),
	         MurimConfigValidator::ValidateWeatherConfig(ValidWeather).bValid);

	FMurimWeatherConfig BadMarkov;
	BadMarkov.MarkovTransitions[0][0][0] = 0.90;
	TestFalse(TEXT("T-CORE-10 Bad Markov rejected"), MurimConfigValidator::ValidateWeatherConfig(BadMarkov).bValid);
	TestEqual(TEXT("T-CORE-10 Bad Markov fallback restores 0.40"), BadMarkov.MarkovTransitions[0][0][0], 0.40);

	FMurimWeatherConfig NanWeather;
	NanWeather.AmbientSlewPerTick = std::numeric_limits<double>::quiet_NaN();
	TestFalse(TEXT("T-CORE-10 NaN AmbientSlewPerTick rejected"),
	          MurimConfigValidator::ValidateWeatherConfig(NanWeather).bValid);
	TestTrue(TEXT("T-CORE-10 NaN AmbientSlewPerTick fallback restores 0.025/18"),
	         FMath::IsNearlyEqual(NanWeather.AmbientSlewPerTick, 0.025 / 18.0, 1e-8));

	// 5. DistrictsConfig & DoorConfig validation
	FMurimDistrictsConfig BadDistricts = FMurimDistrictsConfig::MakeCompiledDefaults();
	BadDistricts.Districts.Pop(); // Only 5 districts
	TestFalse(TEXT("T-CORE-10 DistrictsConfig < 6 districts rejected"),
	          MurimConfigValidator::ValidateDistrictsConfig(BadDistricts).bValid);
	TestEqual(TEXT("T-CORE-10 DistrictsConfig fallback restores 6 districts"), BadDistricts.Districts.Num(), 6);

	FMurimDistrictsConfig DupDistricts = FMurimDistrictsConfig::MakeCompiledDefaults();
	DupDistricts.Districts[1].Id = DupDistricts.Districts[0].Id;
	TestFalse(TEXT("T-CORE-10 DistrictsConfig duplicate district id rejected"),
	          MurimConfigValidator::ValidateDistrictsConfig(DupDistricts).bValid);
	TestEqual(TEXT("T-CORE-10 Duplicate id fallback restores D2_CanalMarket"),
	          DupDistricts.Districts[1].Id, EMurimDistrictId::D2_CanalMarket);

	FMurimDoorConfig BadDoors;
	BadDoors.Variants[0].ClearWidthCm = 120.0; // Below 160 cm minimum
	TestFalse(TEXT("T-CORE-10 DoorConfig < 160 cm clear width rejected"),
	          MurimConfigValidator::ValidateDoorConfig(BadDoors).bValid);
	TestEqual(TEXT("T-CORE-10 DoorConfig fallback restores 170 cm"), BadDoors.Variants[0].ClearWidthCm, 170.0);

	return true;
}
