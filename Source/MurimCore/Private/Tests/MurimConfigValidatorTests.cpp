#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Math/UnrealMathUtility.h"
#include "Misc/AutomationTest.h"
#include "MurimConfigValidator.h"
#include <limits>

namespace MurimConfigValidatorTests
{
constexpr EAutomationTestFlags GMurimConfigTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

template <typename TConfig, typename TValidator>
void CheckDoubleRange(FAutomationTestBase& Test, const TCHAR* Name, const TConfig& ValidBase, TValidator ValidateFn,
                      double TConfig::*Field, double MinVal, double MaxVal, double DefaultVal)
{
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();
	const double PosInf = std::numeric_limits<double>::infinity();
	const double BelowStep = (MinVal > 0.0 && MinVal < 0.1) ? (MinVal * 0.1) : 0.01;
	const double AboveStep = (MaxVal > 0.0 && MaxVal < 0.1) ? (MaxVal * 0.1) : 0.01;

	TConfig AtMin = ValidBase;
	AtMin.*Field = MinVal;
	Test.TestTrue(*FString::Printf(TEXT("%s min boundary accepted"), Name), ValidateFn(AtMin).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s min boundary preserved"), Name), AtMin.*Field, MinVal, 1e-12);

	TConfig AtMax = ValidBase;
	AtMax.*Field = MaxVal;
	Test.TestTrue(*FString::Printf(TEXT("%s max boundary accepted"), Name), ValidateFn(AtMax).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s max boundary preserved"), Name), AtMax.*Field, MaxVal, 1e-12);

	TConfig Below = ValidBase;
	Below.*Field = MinVal - BelowStep;
	const FMurimConfigValidationResult BelowRes = ValidateFn(Below);
	Test.TestFalse(*FString::Printf(TEXT("%s below min rejected"), Name), BelowRes.bValid);
	Test.TestTrue(*FString::Printf(TEXT("%s below min adds warning"), Name), BelowRes.Warnings.Num() > 0);
	Test.TestEqual(*FString::Printf(TEXT("%s below min resets to default"), Name), Below.*Field, DefaultVal, 1e-12);

	TConfig Above = ValidBase;
	Above.*Field = MaxVal + AboveStep;
	const FMurimConfigValidationResult AboveRes = ValidateFn(Above);
	Test.TestFalse(*FString::Printf(TEXT("%s above max rejected"), Name), AboveRes.bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s above max resets to default"), Name), Above.*Field, DefaultVal, 1e-12);

	TConfig WithNaN = ValidBase;
	WithNaN.*Field = QuietNaN;
	Test.TestFalse(*FString::Printf(TEXT("%s NaN rejected"), Name), ValidateFn(WithNaN).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s NaN resets to default"), Name), WithNaN.*Field, DefaultVal, 1e-12);

	TConfig WithInf = ValidBase;
	WithInf.*Field = PosInf;
	Test.TestFalse(*FString::Printf(TEXT("%s +Inf rejected"), Name), ValidateFn(WithInf).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s +Inf resets to default"), Name), WithInf.*Field, DefaultVal, 1e-12);
}

template <typename TConfig, typename TValidator>
void CheckIntRange(FAutomationTestBase& Test, const TCHAR* Name, const TConfig& ValidBase, TValidator ValidateFn,
                   int32 TConfig::*Field, int32 MinVal, int32 MaxVal, int32 DefaultVal)
{
	TConfig AtMin = ValidBase;
	AtMin.*Field = MinVal;
	Test.TestTrue(*FString::Printf(TEXT("%s int min accepted"), Name), ValidateFn(AtMin).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s int min preserved"), Name), AtMin.*Field, MinVal);

	TConfig AtMax = ValidBase;
	AtMax.*Field = MaxVal;
	Test.TestTrue(*FString::Printf(TEXT("%s int max accepted"), Name), ValidateFn(AtMax).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s int max preserved"), Name), AtMax.*Field, MaxVal);

	TConfig Below = ValidBase;
	Below.*Field = MinVal - 1;
	Test.TestFalse(*FString::Printf(TEXT("%s int below min rejected"), Name), ValidateFn(Below).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s int below min resets"), Name), Below.*Field, DefaultVal);

	TConfig Above = ValidBase;
	Above.*Field = MaxVal + 1;
	Test.TestFalse(*FString::Printf(TEXT("%s int above max rejected"), Name), ValidateFn(Above).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s int above max resets"), Name), Above.*Field, DefaultVal);
}

template <typename TConfig, typename TValidator>
void CheckVec3Finite(FAutomationTestBase& Test, const TCHAR* Name, const TConfig& ValidBase, TValidator ValidateFn,
                     FMurimVec3 TConfig::*Field, const FMurimVec3& DefaultVal)
{
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();
	const double PosInf = std::numeric_limits<double>::infinity();
	const double NegInf = -std::numeric_limits<double>::infinity();

	TConfig BadX = ValidBase;
	(BadX.*Field).X = QuietNaN;
	Test.TestFalse(*FString::Printf(TEXT("%s X NaN rejected"), Name), ValidateFn(BadX).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s X NaN resets"), Name), (BadX.*Field).X, DefaultVal.X, 1e-12);

	TConfig BadY = ValidBase;
	(BadY.*Field).Y = PosInf;
	Test.TestFalse(*FString::Printf(TEXT("%s Y +Inf rejected"), Name), ValidateFn(BadY).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s Y +Inf resets"), Name), (BadY.*Field).Y, DefaultVal.Y, 1e-12);

	TConfig BadZ = ValidBase;
	(BadZ.*Field).Z = NegInf;
	Test.TestFalse(*FString::Printf(TEXT("%s Z -Inf rejected"), Name), ValidateFn(BadZ).bValid);
	Test.TestEqual(*FString::Printf(TEXT("%s Z -Inf resets"), Name), (BadZ.*Field).Z, DefaultVal.Z, 1e-12);
}

void CheckColorUnit(FAutomationTestBase& Test, const TCHAR* Name, FMurimLinearColor FMurimWeatherConfig::*Field,
                    const FMurimLinearColor& DefaultVal)
{
	const float QuietNaNF = std::numeric_limits<float>::quiet_NaN();
	const float PosInfF = std::numeric_limits<float>::infinity();

	FMurimWeatherConfig AtZero;
	AtZero.*Field = FMurimLinearColor{0.0f, 0.0f, 0.0f, 1.0f};
	Test.TestTrue(*FString::Printf(TEXT("%s zero accepted"), Name),
	              MurimConfigValidator::ValidateWeatherConfig(AtZero).bValid);

	FMurimWeatherConfig AtTwo;
	AtTwo.*Field = FMurimLinearColor{2.0f, 2.0f, 2.0f, 1.0f};
	Test.TestTrue(*FString::Printf(TEXT("%s 2.0 accepted"), Name),
	              MurimConfigValidator::ValidateWeatherConfig(AtTwo).bValid);

	const FMurimLinearColor InvalidColors[] = {
	    {QuietNaNF, 1.0f, 1.0f, 1.0f}, {1.0f, PosInfF, 1.0f, 1.0f}, {1.0f, 1.0f, QuietNaNF, 1.0f},
	    {1.0f, 1.0f, 1.0f, PosInfF},   {-0.01f, 1.0f, 1.0f, 1.0f},  {2.01f, 1.0f, 1.0f, 1.0f},
	    {1.0f, -0.01f, 1.0f, 1.0f},    {1.0f, 2.01f, 1.0f, 1.0f},   {1.0f, 1.0f, -0.01f, 1.0f},
	    {1.0f, 1.0f, 2.01f, 1.0f},
	};
	for (int32 CaseIdx = 0; CaseIdx < static_cast<int32>(UE_ARRAY_COUNT(InvalidColors)); ++CaseIdx)
	{
		FMurimWeatherConfig Bad;
		Bad.*Field = InvalidColors[CaseIdx];
		Test.TestFalse(*FString::Printf(TEXT("%s invalid color case %d rejected"), Name, CaseIdx),
		               MurimConfigValidator::ValidateWeatherConfig(Bad).bValid);
		Test.TestEqual(*FString::Printf(TEXT("%s invalid color case %d resets R"), Name, CaseIdx), (Bad.*Field).R,
		               DefaultVal.R, 1e-6f);
	}
}
} // namespace MurimConfigValidatorTests

// T-CORE-10: MurimConfigValidator rejects NaN/Inf, negative, inverted bounds, and invalid schemaVersion across all
// v0.2.0 POD configs.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimConfigT10Test, "MurimCore.Config.T_CORE_10_ValidatorAndFallbacks",
                                 MurimConfigValidatorTests::GMurimConfigTestFlags)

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
	          static_cast<uint8>(DupDistricts.Districts[1].Id), static_cast<uint8>(EMurimDistrictId::D2_CanalMarket));

	FMurimDoorConfig BadDoors;
	BadDoors.Variants[0].ClearWidthCm = 120.0; // Below 160 cm minimum
	TestFalse(TEXT("T-CORE-10 DoorConfig < 160 cm clear width rejected"),
	          MurimConfigValidator::ValidateDoorConfig(BadDoors).bValid);
	TestEqual(TEXT("T-CORE-10 DoorConfig fallback restores 170 cm"), BadDoors.Variants[0].ClearWidthCm, 170.0);

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimConfigBoundsGhostClockDistrictsTest,
                                 "MurimCore.Config.BoundsGhostClockAndDistrictDefaults",
                                 MurimConfigValidatorTests::GMurimConfigTestFlags)

bool FMurimConfigBoundsGhostClockDistrictsTest::RunTest(const FString& Parameters)
{
	using namespace MurimConfigValidatorTests;
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();
	const double PosInf = std::numeric_limits<double>::infinity();

	// --- 1. ShuangjinBoundsConfig ---
	{
		const FMurimShuangjinBoundsConfig Def;
		FMurimShuangjinBoundsConfig Custom = Def;
		Custom.VertexSpacingCm = 200.0;
		Custom.SoftClampMarginCm = 500.0;
		Custom.SkyCeilingZCm = 20000.0;
		Custom.LanternWardCenterCm = FMurimVec3{-100000.0, 500.0, 10.0};
		TestTrue(TEXT("Bounds custom valid accepted"), MurimConfigValidator::ValidateShuangjinBounds(Custom).bValid);
		TestEqual(TEXT("Bounds custom VertexSpacing preserved"), Custom.VertexSpacingCm, 200.0, 1e-12);
		TestEqual(TEXT("Bounds custom SkyCeiling preserved"), Custom.SkyCeilingZCm, 20000.0, 1e-12);

		FMurimShuangjinBoundsConfig BadSchema = Custom;
		BadSchema.SchemaVersion = 2;
		TestFalse(TEXT("Bounds bad schema rejected"), MurimConfigValidator::ValidateShuangjinBounds(BadSchema).bValid);
		TestEqual(TEXT("Bounds bad schema resets whole struct"), BadSchema.SkyCeilingZCm, Def.SkyCeilingZCm, 1e-12);

		auto Val = MurimConfigValidator::ValidateShuangjinBounds;
		CheckIntRange(*this, TEXT("Bounds.LandscapeResolution"), Def, Val,
		              &FMurimShuangjinBoundsConfig::LandscapeResolution, 257, 16385, Def.LandscapeResolution);
		CheckDoubleRange(*this, TEXT("Bounds.VertexSpacingCm"), Def, Val,
		                 &FMurimShuangjinBoundsConfig::VertexSpacingCm, 10.0, 1000.0, Def.VertexSpacingCm);
		CheckDoubleRange(*this, TEXT("Bounds.LandscapeZScale"), Def, Val,
		                 &FMurimShuangjinBoundsConfig::LandscapeZScale, 1.0, 10000.0, Def.LandscapeZScale);
		CheckDoubleRange(*this, TEXT("Bounds.MinWaterClearanceCm"), Def, Val,
		                 &FMurimShuangjinBoundsConfig::MinWaterClearanceCm, 28.0, 5000.0, Def.MinWaterClearanceCm);
		CheckDoubleRange(*this, TEXT("Bounds.SkyCeilingZCm"), Def, Val, &FMurimShuangjinBoundsConfig::SkyCeilingZCm,
		                 1095.0, 500000.0, Def.SkyCeilingZCm);
		CheckDoubleRange(*this, TEXT("Bounds.ShelterBoundsMinXCm"), Def, Val,
		                 &FMurimShuangjinBoundsConfig::ShelterBoundsMinXCm, -100000.0, Def.PlayableMinXCm,
		                 Def.ShelterBoundsMinXCm);
		CheckDoubleRange(*this, TEXT("Bounds.ShelterBoundsMaxXCm"), Def, Val,
		                 &FMurimShuangjinBoundsConfig::ShelterBoundsMaxXCm, Def.PlayableMaxXCm, 100000.0,
		                 Def.ShelterBoundsMaxXCm);
		CheckDoubleRange(*this, TEXT("Bounds.ShelterBoundsMinYCm"), Def, Val,
		                 &FMurimShuangjinBoundsConfig::ShelterBoundsMinYCm, -100000.0, Def.PlayableMinYCm,
		                 Def.ShelterBoundsMinYCm);
		CheckDoubleRange(*this, TEXT("Bounds.ShelterBoundsMaxYCm"), Def, Val,
		                 &FMurimShuangjinBoundsConfig::ShelterBoundsMaxYCm, Def.PlayableMaxYCm, 100000.0,
		                 Def.ShelterBoundsMaxYCm);
		CheckDoubleRange(*this, TEXT("Bounds.HorizonOuterRadiusCm"), Def, Val,
		                 &FMurimShuangjinBoundsConfig::HorizonOuterRadiusCm, Def.HorizonInnerHalfExtentCm + 1000.0,
		                 10000000.0, Def.HorizonOuterRadiusCm);
		CheckVec3Finite(*this, TEXT("Bounds.LanternWardCenterCm"), Def, Val,
		                &FMurimShuangjinBoundsConfig::LanternWardCenterCm, Def.LanternWardCenterCm);

		// Coupled bounds: LandscapeHalfExtentCm, HorizonInnerHalfExtentCm, WaterSurfaceZCm, Playable X/Y, SoftClamp.
		FMurimShuangjinBoundsConfig Compact = Def;
		Compact.PlayableMinXCm = -1000.0;
		Compact.PlayableMaxXCm = 1000.0;
		Compact.PlayableMinYCm = -1000.0;
		Compact.PlayableMaxYCm = 1000.0;
		Compact.SoftClampMarginCm = 100.0;
		Compact.ShelterBoundsMinXCm = -50400.0;
		Compact.ShelterBoundsMaxXCm = 50400.0;
		Compact.ShelterBoundsMinYCm = -50400.0;
		Compact.ShelterBoundsMaxYCm = 50400.0;
		CheckDoubleRange(*this, TEXT("Bounds.LandscapeHalfExtentCm"), Compact, Val,
		                 &FMurimShuangjinBoundsConfig::LandscapeHalfExtentCm, 1000.0, 2000000.0,
		                 Def.LandscapeHalfExtentCm);

		FMurimShuangjinBoundsConfig WideHorizon = Def;
		WideHorizon.HorizonOuterRadiusCm = 5000000.0;
		CheckDoubleRange(*this, TEXT("Bounds.HorizonInnerHalfExtentCm"), WideHorizon, Val,
		                 &FMurimShuangjinBoundsConfig::HorizonInnerHalfExtentCm, 1000.0, 2000000.0,
		                 Def.HorizonInnerHalfExtentCm);

		FMurimShuangjinBoundsConfig WaterLow = Def;
		WaterLow.WaterSurfaceZCm = -10000.0;
		TestTrue(TEXT("Bounds.WaterSurfaceZCm -10000 accepted"), Val(WaterLow).bValid);
		WaterLow.WaterSurfaceZCm = -10001.0;
		TestFalse(TEXT("Bounds.WaterSurfaceZCm -10001 rejected"), Val(WaterLow).bValid);
		FMurimShuangjinBoundsConfig WaterHigh = Def;
		WaterHigh.WaterSurfaceZCm = 10001.0;
		TestFalse(TEXT("Bounds.WaterSurfaceZCm 10001 rejected"), Val(WaterHigh).bValid);

		// Playable X/Y coupled with ShelterBounds and SoftClampMarginCm (both HalfSpanX < HalfSpanY and Y < X).
		FMurimShuangjinBoundsConfig WideShelter = Def;
		WideShelter.ShelterBoundsMinXCm = -50400.0;
		WideShelter.ShelterBoundsMaxXCm = 50400.0;
		WideShelter.ShelterBoundsMinYCm = -50400.0;
		WideShelter.ShelterBoundsMaxYCm = 50400.0;
		WideShelter.SoftClampMarginCm = 100.0;
		CheckDoubleRange(*this, TEXT("Bounds.PlayableMinXCm"), WideShelter, Val,
		                 &FMurimShuangjinBoundsConfig::PlayableMinXCm, -50400.0, 0.0, Def.PlayableMinXCm);
		CheckDoubleRange(*this, TEXT("Bounds.PlayableMaxXCm"), WideShelter, Val,
		                 &FMurimShuangjinBoundsConfig::PlayableMaxXCm, Def.PlayableMinXCm + 1000.0, 50400.0,
		                 Def.PlayableMaxXCm);
		CheckDoubleRange(*this, TEXT("Bounds.PlayableMinYCm"), WideShelter, Val,
		                 &FMurimShuangjinBoundsConfig::PlayableMinYCm, -50400.0, 0.0, Def.PlayableMinYCm);
		CheckDoubleRange(*this, TEXT("Bounds.PlayableMaxYCm"), WideShelter, Val,
		                 &FMurimShuangjinBoundsConfig::PlayableMaxYCm, Def.PlayableMinYCm + 1000.0, 50400.0,
		                 Def.PlayableMaxYCm);

		// SoftClampMarginCm when HalfSpanX (24500) < HalfSpanY (28000): MaxMargin - 1 = 24499.
		CheckDoubleRange(*this, TEXT("Bounds.SoftClampMarginCm (X<Y)"), Def, Val,
		                 &FMurimShuangjinBoundsConfig::SoftClampMarginCm, 0.0, 24499.0, Def.SoftClampMarginCm);
		// SoftClampMarginCm when HalfSpanY (10000) < HalfSpanX (24500): MaxMargin - 1 = 9999.
		FMurimShuangjinBoundsConfig NarrowY = WideShelter;
		NarrowY.PlayableMinYCm = -10000.0;
		NarrowY.PlayableMaxYCm = 10000.0;
		CheckDoubleRange(*this, TEXT("Bounds.SoftClampMarginCm (Y<X)"), NarrowY, Val,
		                 &FMurimShuangjinBoundsConfig::SoftClampMarginCm, 0.0, 9999.0, Def.SoftClampMarginCm);
	}

	// --- 2. GhostCameraConfig ---
	{
		const FMurimGhostCameraConfig Def;
		FMurimGhostCameraConfig Custom = Def;
		Custom.FovDeg = 82.0;
		Custom.WheelStepFactor = 1.5;
		Custom.HomeYawDeg = -45.0;
		TestTrue(TEXT("GhostCam custom valid accepted"), MurimConfigValidator::ValidateGhostCameraConfig(Custom).bValid);
		TestEqual(TEXT("GhostCam custom FovDeg preserved"), Custom.FovDeg, 82.0, 1e-12);
		TestEqual(TEXT("GhostCam custom WheelStepFactor preserved"), Custom.WheelStepFactor, 1.5, 1e-12);

		FMurimGhostCameraConfig BadSchema = Custom;
		BadSchema.SchemaVersion = 0;
		TestFalse(TEXT("GhostCam bad schema rejected"),
		          MurimConfigValidator::ValidateGhostCameraConfig(BadSchema).bValid);
		TestEqual(TEXT("GhostCam bad schema resets whole struct"), BadSchema.FovDeg, Def.FovDeg, 1e-12);

		auto Val = MurimConfigValidator::ValidateGhostCameraConfig;
		CheckDoubleRange(*this, TEXT("GhostCam.FovDeg"), Def, Val, &FMurimGhostCameraConfig::FovDeg, 30.0, 120.0,
		                 Def.FovDeg);
		CheckDoubleRange(*this, TEXT("GhostCam.CollisionSphereRadiusCm"), Def, Val,
		                 &FMurimGhostCameraConfig::CollisionSphereRadiusCm, 5.0, 200.0, Def.CollisionSphereRadiusCm);
		CheckIntRange(*this, TEXT("GhostCam.MaxSlideIterations"), Def, Val,
		              &FMurimGhostCameraConfig::MaxSlideIterations, 1, 8, Def.MaxSlideIterations);
		CheckDoubleRange(*this, TEXT("GhostCam.MinPitchDeg"), Def, Val, &FMurimGhostCameraConfig::MinPitchDeg, -89.0,
		                 -10.0, Def.MinPitchDeg);
		CheckDoubleRange(*this, TEXT("GhostCam.MaxPitchDeg"), Def, Val, &FMurimGhostCameraConfig::MaxPitchDeg, 10.0,
		                 89.0, Def.MaxPitchDeg);
		CheckDoubleRange(*this, TEXT("GhostCam.MouseDegPerCount"), Def, Val, &FMurimGhostCameraConfig::MouseDegPerCount,
		                 0.01, 5.0, Def.MouseDegPerCount);
		CheckDoubleRange(*this, TEXT("GhostCam.DefaultSensitivity"), Def, Val,
		                 &FMurimGhostCameraConfig::DefaultSensitivity, Def.MinSensitivity, Def.MaxSensitivity,
		                 Def.DefaultSensitivity);
		CheckDoubleRange(*this, TEXT("GhostCam.DefaultBaseFlightSpeed"), Def, Val,
		                 &FMurimGhostCameraConfig::DefaultBaseFlightSpeedCmPerSec, Def.MinUserBaseSpeedCmPerSec,
		                 Def.MaxUserBaseSpeedCmPerSec, Def.DefaultBaseFlightSpeedCmPerSec);
		CheckDoubleRange(*this, TEXT("GhostCam.MinSessionSpeed"), Def, Val,
		                 &FMurimGhostCameraConfig::MinSessionSpeedCmPerSec, 10.0, Def.MinUserBaseSpeedCmPerSec,
		                 Def.MinSessionSpeedCmPerSec);
		CheckDoubleRange(*this, TEXT("GhostCam.MaxSessionSpeed"), Def, Val,
		                 &FMurimGhostCameraConfig::MaxSessionSpeedCmPerSec, Def.MaxUserBaseSpeedCmPerSec, 50000.0,
		                 Def.MaxSessionSpeedCmPerSec);
		CheckDoubleRange(*this, TEXT("GhostCam.WheelStepFactor"), Def, Val, &FMurimGhostCameraConfig::WheelStepFactor,
		                 1.01, 3.0, Def.WheelStepFactor);
		CheckDoubleRange(*this, TEXT("GhostCam.ShiftMultiplier"), Def, Val, &FMurimGhostCameraConfig::ShiftMultiplier,
		                 1.0, 10.0, Def.ShiftMultiplier);
		CheckDoubleRange(*this, TEXT("GhostCam.AltMultiplier"), Def, Val, &FMurimGhostCameraConfig::AltMultiplier, 0.05,
		                 1.0, Def.AltMultiplier);
		CheckDoubleRange(*this, TEXT("GhostCam.AccelTauSec"), Def, Val, &FMurimGhostCameraConfig::AccelTauSec, 0.0, 2.0,
		                 Def.AccelTauSec);
		CheckDoubleRange(*this, TEXT("GhostCam.DecelTauSec"), Def, Val, &FMurimGhostCameraConfig::DecelTauSec, 0.0, 2.0,
		                 Def.DecelTauSec);
		CheckDoubleRange(*this, TEXT("GhostCam.MaxFrameDtSec"), Def, Val, &FMurimGhostCameraConfig::MaxFrameDtSec, 0.01,
		                 1.0, Def.MaxFrameDtSec);
		CheckDoubleRange(*this, TEXT("GhostCam.DoorInteractReachCm"), Def, Val,
		                 &FMurimGhostCameraConfig::DoorInteractReachCm, 50.0, 2000.0, Def.DoorInteractReachCm);
		CheckDoubleRange(*this, TEXT("GhostCam.DoorNudgeMarginCm"), Def, Val,
		                 &FMurimGhostCameraConfig::DoorNudgeMarginCm, 1.0, 200.0, Def.DoorNudgeMarginCm);
		CheckDoubleRange(*this, TEXT("GhostCam.HomeYawDeg"), Def, Val, &FMurimGhostCameraConfig::HomeYawDeg, -360.0,
		                 360.0, Def.HomeYawDeg);
		CheckDoubleRange(*this, TEXT("GhostCam.HomePitchDeg"), Def, Val, &FMurimGhostCameraConfig::HomePitchDeg,
		                 Def.MinPitchDeg, Def.MaxPitchDeg, Def.HomePitchDeg);
		CheckDoubleRange(*this, TEXT("GhostCam.HomeTransitionDurationSec"), Def, Val,
		                 &FMurimGhostCameraConfig::HomeTransitionDurationSec, 0.05, 10.0,
		                 Def.HomeTransitionDurationSec);
		CheckDoubleRange(*this, TEXT("GhostCam.TitleDriftPeriodSec"), Def, Val,
		                 &FMurimGhostCameraConfig::TitleDriftPeriodSec, 1.0, 600.0, Def.TitleDriftPeriodSec);

		CheckVec3Finite(*this, TEXT("GhostCam.HomePosCm"), Def, Val, &FMurimGhostCameraConfig::HomePosCm,
		                Def.HomePosCm);
		CheckVec3Finite(*this, TEXT("GhostCam.TitleDriftStartPosCm"), Def, Val,
		                &FMurimGhostCameraConfig::TitleDriftStartPosCm, Def.TitleDriftStartPosCm);
		CheckVec3Finite(*this, TEXT("GhostCam.TitleDriftEndPosCm"), Def, Val,
		                &FMurimGhostCameraConfig::TitleDriftEndPosCm, Def.TitleDriftEndPosCm);
		CheckVec3Finite(*this, TEXT("GhostCam.TitleDriftLookTargetCm"), Def, Val,
		                &FMurimGhostCameraConfig::TitleDriftLookTargetCm, Def.TitleDriftLookTargetCm);

		// Coupled inverted sensitivity / speed / home pitch checks.
		FMurimGhostCameraConfig InvSens = Def;
		InvSens.MinSensitivity = 2.0;
		InvSens.MaxSensitivity = 1.5;
		TestFalse(TEXT("GhostCam inverted MaxSensitivity < MinSensitivity rejected"), Val(InvSens).bValid);
		FMurimGhostCameraConfig InvBaseSpd = Def;
		InvBaseSpd.MinUserBaseSpeedCmPerSec = 1000.0;
		InvBaseSpd.MaxUserBaseSpeedCmPerSec = 800.0;
		TestFalse(TEXT("GhostCam inverted MaxUserBaseSpeed < MinUserBaseSpeed rejected"), Val(InvBaseSpd).bValid);
		FMurimGhostCameraConfig BadMinSens = Def;
		BadMinSens.MinSensitivity = 0.04;
		TestFalse(TEXT("GhostCam MinSensitivity < 0.05 rejected"), Val(BadMinSens).bValid);
		FMurimGhostCameraConfig BadMinBase = Def;
		BadMinBase.MinUserBaseSpeedCmPerSec = 49.0;
		TestFalse(TEXT("GhostCam MinUserBaseSpeed < 50 rejected"), Val(BadMinBase).bValid);
	}

	// --- 3. ClockConfig ---
	{
		const FMurimClockConfig Def;
		auto Val = MurimConfigValidator::ValidateClockConfig;

		FMurimClockConfig HighMaxDelta = Def;
		HighMaxDelta.MaxDeltaSeconds = 1.0;
		CheckDoubleRange(*this, TEXT("Clock.BaseTickSeconds"), HighMaxDelta, Val, &FMurimClockConfig::BaseTickSeconds,
		                 0.005, 1.0, Def.BaseTickSeconds);
		CheckDoubleRange(*this, TEXT("Clock.MaxDeltaSeconds"), Def, Val, &FMurimClockConfig::MaxDeltaSeconds,
		                 Def.BaseTickSeconds, 1.0, Def.MaxDeltaSeconds);
		CheckIntRange(*this, TEXT("Clock.TicksPerGameHour"), Def, Val, &FMurimClockConfig::TicksPerGameHour, 1, 20000,
		              Def.TicksPerGameHour);
		CheckIntRange(*this, TEXT("Clock.DaysPerSeason"), Def, Val, &FMurimClockConfig::DaysPerSeason, 1, 365,
		              Def.DaysPerSeason);
		CheckIntRange(*this, TEXT("Clock.SeasonsPerYear"), Def, Val, &FMurimClockConfig::SeasonsPerYear, 4, 4,
		              Def.SeasonsPerYear);
		CheckIntRange(*this, TEXT("Clock.InitialYear"), Def, Val, &FMurimClockConfig::InitialYear, 1, 9999,
		              Def.InitialYear);
		CheckIntRange(*this, TEXT("Clock.InitialSeasonIndex"), Def, Val, &FMurimClockConfig::InitialSeasonIndex, 0, 3,
		              Def.InitialSeasonIndex);
		CheckIntRange(*this, TEXT("Clock.InitialDayOfSeason"), Def, Val, &FMurimClockConfig::InitialDayOfSeason, 1,
		              Def.DaysPerSeason, Def.InitialDayOfSeason);
		CheckIntRange(*this, TEXT("Clock.InitialTickInDay"), Def, Val, &FMurimClockConfig::InitialTickInDay, 0,
		              Def.TicksPerGameDay - 1, Def.InitialTickInDay);
		CheckIntRange(*this, TEXT("Clock.TitleTickInDay"), Def, Val, &FMurimClockConfig::TitleTickInDay, 0,
		              Def.TicksPerGameDay - 1, Def.TitleTickInDay);

		// TicksPerGameDay with compatible small phase ticks.
		FMurimClockConfig SmallDay = Def;
		SmallDay.InitialTickInDay = 0;
		SmallDay.TitleTickInDay = 0;
		SmallDay.DawnStartTick = 4;
		SmallDay.DayStartTick = 8;
		SmallDay.DuskStartTick = 12;
		SmallDay.NightStartTick = 16;
		CheckIntRange(*this, TEXT("Clock.TicksPerGameDay"), SmallDay, Val, &FMurimClockConfig::TicksPerGameDay, 24,
		              480000, Def.TicksPerGameDay);

		// Monotone phase tick boundaries: Dawn < Day < Dusk < Night < TicksPerGameDay.
		FMurimClockConfig MinPhases = Def;
		MinPhases.DawnStartTick = 0;
		MinPhases.DayStartTick = 1;
		MinPhases.DuskStartTick = 2;
		MinPhases.NightStartTick = 3;
		TestTrue(TEXT("Clock tight lower phases accepted"), Val(MinPhases).bValid);

		FMurimClockConfig MaxPhases = Def;
		MaxPhases.DawnStartTick = Def.TicksPerGameDay - 4;
		MaxPhases.DayStartTick = Def.TicksPerGameDay - 3;
		MaxPhases.DuskStartTick = Def.TicksPerGameDay - 2;
		MaxPhases.NightStartTick = Def.TicksPerGameDay - 1;
		TestTrue(TEXT("Clock tight upper phases accepted"), Val(MaxPhases).bValid);

		FMurimClockConfig EqDay = Def;
		EqDay.DayStartTick = EqDay.DawnStartTick;
		TestFalse(TEXT("Clock DayStartTick == DawnStartTick rejected"), Val(EqDay).bValid);
		FMurimClockConfig EqDusk = Def;
		EqDusk.DuskStartTick = EqDusk.DayStartTick;
		TestFalse(TEXT("Clock DuskStartTick == DayStartTick rejected"), Val(EqDusk).bValid);
		FMurimClockConfig EqNight = Def;
		EqNight.NightStartTick = EqNight.DuskStartTick;
		TestFalse(TEXT("Clock NightStartTick == DuskStartTick rejected"), Val(EqNight).bValid);
		FMurimClockConfig OutNight = Def;
		OutNight.NightStartTick = Def.TicksPerGameDay;
		TestFalse(TEXT("Clock NightStartTick == TicksPerGameDay rejected"), Val(OutNight).bValid);
	}

	// --- 4. FMurimDistrictsConfig::MakeCompiledDefaults() & ValidateDistrictsConfig ---
	{
		const FMurimDistrictsConfig Defaults = FMurimDistrictsConfig::MakeCompiledDefaults();
		FMurimDistrictsConfig Copy = Defaults;
		TestTrue(TEXT("MakeCompiledDefaults passes ValidateDistrictsConfig"),
		         MurimConfigValidator::ValidateDistrictsConfig(Copy).bValid);
		TestEqual(TEXT("MakeCompiledDefaults SchemaVersion == 1"), Defaults.SchemaVersion, 1);
		TestEqual(TEXT("MakeCompiledDefaults Hysteresis == 150"), Defaults.DistrictHysteresisCm, 150.0, 0.0);
		TestEqual(TEXT("MakeCompiledDefaults has 6 districts"), Defaults.Districts.Num(), 6);

		// Verify all 6 IDs unique/in order, centroids inside rects, and zero pairwise interior overlap.
		for (int32 i = 0; i < Defaults.Districts.Num(); ++i)
		{
			const FMurimDistrictRect& R = Defaults.Districts[i];
			TestEqual(TEXT("MakeCompiledDefaults district enum index"), static_cast<int32>(R.Id), i);
			TestFalse(TEXT("MakeCompiledDefaults DisplayName non-empty"), R.DisplayName.IsEmpty());
			TestTrue(TEXT("MakeCompiledDefaults centroid strictly inside rect"),
			         R.CentroidXCm > R.MinXCm && R.CentroidXCm < R.MaxXCm && R.CentroidYCm > R.MinYCm &&
			             R.CentroidYCm < R.MaxYCm);
			for (int32 j = i + 1; j < Defaults.Districts.Num(); ++j)
			{
				const FMurimDistrictRect& O = Defaults.Districts[j];
				const double OverlapX = FMath::Min(R.MaxXCm, O.MaxXCm) - FMath::Max(R.MinXCm, O.MinXCm);
				const double OverlapY = FMath::Min(R.MaxYCm, O.MaxYCm) - FMath::Max(R.MinYCm, O.MinYCm);
				TestFalse(TEXT("MakeCompiledDefaults rects do not overlap"), OverlapX > 0.0 && OverlapY > 0.0);
			}
		}

		// Valid custom DistrictsConfig preserves custom hysteresis and display name.
		FMurimDistrictsConfig CustomDist = Defaults;
		CustomDist.DistrictHysteresisCm = 225.0;
		CustomDist.Districts[0].DisplayName = TEXT("Custom Wharves");
		TestTrue(TEXT("Districts custom valid accepted"),
		         MurimConfigValidator::ValidateDistrictsConfig(CustomDist).bValid);
		TestEqual(TEXT("Districts custom hysteresis preserved"), CustomDist.DistrictHysteresisCm, 225.0, 1e-12);
		TestEqual(TEXT("Districts custom DisplayName preserved"), CustomDist.Districts[0].DisplayName,
		          FString(TEXT("Custom Wharves")));

		// Schema, hysteresis bounds, district count != 6, invalid ID, and every IsValidDistrictRect operand.
		auto Val = MurimConfigValidator::ValidateDistrictsConfig;
		FMurimDistrictsConfig BadSchema = CustomDist;
		BadSchema.SchemaVersion = 2;
		TestFalse(TEXT("Districts bad schema rejected"), Val(BadSchema).bValid);
		TestEqual(TEXT("Districts bad schema resets hysteresis"), BadSchema.DistrictHysteresisCm, 150.0, 1e-12);

		CheckDoubleRange(*this, TEXT("Districts.DistrictHysteresisCm"), Defaults, Val,
		                 &FMurimDistrictsConfig::DistrictHysteresisCm, 0.0, 1000.0, 150.0);

		FMurimDistrictsConfig EmptyDist = Defaults;
		EmptyDist.Districts.Reset();
		TestFalse(TEXT("Districts empty array rejected"), Val(EmptyDist).bValid);
		TestEqual(TEXT("Districts empty array restores 6"), EmptyDist.Districts.Num(), 6);

		FMurimDistrictsConfig SevenDist = Defaults;
		SevenDist.Districts.Add(Defaults.Districts[0]);
		TestFalse(TEXT("Districts 7 entries rejected"), Val(SevenDist).bValid);

		FMurimDistrictsConfig InvalidId = Defaults;
		InvalidId.Districts[5].Id = EMurimDistrictId::Count;
		TestFalse(TEXT("Districts Count enum ID rejected"), Val(InvalidId).bValid);

		auto RejectMutatedRect = [&](const TCHAR* Desc, auto Mutator)
		{
			FMurimDistrictsConfig Mut = Defaults;
			Mutator(Mut.Districts[2]);
			TestFalse(Desc, Val(Mut).bValid);
			TestEqual(TEXT("Invalid rect restores default D3 name"), Mut.Districts[2].DisplayName,
			          Defaults.Districts[2].DisplayName);
		};
		RejectMutatedRect(TEXT("District empty DisplayName rejected"),
		                  [](FMurimDistrictRect& R) { R.DisplayName.Empty(); });
		RejectMutatedRect(TEXT("District NaN MinXCm rejected"), [&](FMurimDistrictRect& R) { R.MinXCm = QuietNaN; });
		RejectMutatedRect(TEXT("District +Inf MaxXCm rejected"), [&](FMurimDistrictRect& R) { R.MaxXCm = PosInf; });
		RejectMutatedRect(TEXT("District NaN MinYCm rejected"), [&](FMurimDistrictRect& R) { R.MinYCm = QuietNaN; });
		RejectMutatedRect(TEXT("District +Inf MaxYCm rejected"), [&](FMurimDistrictRect& R) { R.MaxYCm = PosInf; });
		RejectMutatedRect(TEXT("District NaN CentroidXCm rejected"),
		                  [&](FMurimDistrictRect& R) { R.CentroidXCm = QuietNaN; });
		RejectMutatedRect(TEXT("District +Inf CentroidYCm rejected"),
		                  [&](FMurimDistrictRect& R) { R.CentroidYCm = PosInf; });
		RejectMutatedRect(TEXT("District degenerate MaxX == MinX rejected"),
		                  [](FMurimDistrictRect& R) { R.MaxXCm = R.MinXCm; });
		RejectMutatedRect(TEXT("District inverted MaxX < MinX rejected"),
		                  [](FMurimDistrictRect& R) { R.MaxXCm = R.MinXCm - 10.0; });
		RejectMutatedRect(TEXT("District degenerate MaxY == MinY rejected"),
		                  [](FMurimDistrictRect& R) { R.MaxYCm = R.MinYCm; });
		RejectMutatedRect(TEXT("District inverted MaxY < MinY rejected"),
		                  [](FMurimDistrictRect& R) { R.MaxYCm = R.MinYCm - 10.0; });
	}

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimConfigHeroMovementAndCameraTest,
                                 "MurimCore.Config.HeroMovementAndHeroCameraBounds",
                                 MurimConfigValidatorTests::GMurimConfigTestFlags)

bool FMurimConfigHeroMovementAndCameraTest::RunTest(const FString& Parameters)
{
	using namespace MurimConfigValidatorTests;
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();

	// --- 1. ValidateHeroMovementConfig: custom valid preservation, schema, Vec3, and all 42 scalar bounds ---
	{
		const FMurimHeroMovementConfig Def;
		FMurimHeroMovementConfig Custom = Def;
		Custom.WalkSpeedCmPerSec = 165.0;
		Custom.GaitChangeSec = 0.25;
		Custom.MaxStepHeightCm = 40.0;
		Custom.StartFeetCm = FMurimVec3{100.0, 200.0, 300.0};
		TestTrue(TEXT("HeroMovement default accepted"),
		         MurimConfigValidator::ValidateHeroMovementConfig(Custom).bValid);
		TestEqual(TEXT("HeroMovement custom WalkSpeed preserved"), Custom.WalkSpeedCmPerSec, 165.0, 1e-12);
		TestEqual(TEXT("HeroMovement custom StartFeet.X preserved"), Custom.StartFeetCm.X, 100.0, 1e-12);

		FMurimHeroMovementConfig BadSchema = Custom;
		BadSchema.SchemaVersion = 2;
		TestFalse(TEXT("HeroMovement bad schema rejected"),
		          MurimConfigValidator::ValidateHeroMovementConfig(BadSchema).bValid);
		TestEqual(TEXT("HeroMovement bad schema resets whole struct"), BadSchema.WalkSpeedCmPerSec,
		          Def.WalkSpeedCmPerSec, 1e-12);

		auto Val = MurimConfigValidator::ValidateHeroMovementConfig;
		CheckDoubleRange(*this, TEXT("HeroMove.HeroHeightCm"), Def, Val, &FMurimHeroMovementConfig::HeroHeightCm, 140.0,
		                 210.0, Def.HeroHeightCm);
		CheckDoubleRange(*this, TEXT("HeroMove.CapsuleRadiusCm"), Def, Val, &FMurimHeroMovementConfig::CapsuleRadiusCm,
		                 20.0, 40.0, Def.CapsuleRadiusCm);
		CheckDoubleRange(*this, TEXT("HeroMove.CapsuleHalfHeightCm"), Def, Val,
		                 &FMurimHeroMovementConfig::CapsuleHalfHeightCm, 80.0, 100.0, Def.CapsuleHalfHeightCm);
		CheckDoubleRange(*this, TEXT("HeroMove.WalkSpeedCmPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::WalkSpeedCmPerSec, 80.0, 220.0, Def.WalkSpeedCmPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.JogSpeedCmPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::JogSpeedCmPerSec, 220.0, 500.0, Def.JogSpeedCmPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.SprintSpeedCmPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::SprintSpeedCmPerSec, 500.0, 670.0, Def.SprintSpeedCmPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.WalkStepsPerSec"), Def, Val, &FMurimHeroMovementConfig::WalkStepsPerSec,
		                 1.2, 2.6, Def.WalkStepsPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.JogStepsPerSec"), Def, Val, &FMurimHeroMovementConfig::JogStepsPerSec,
		                 2.2, 3.6, Def.JogStepsPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.SprintStepsPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::SprintStepsPerSec, 3.0, 4.6, Def.SprintStepsPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.WalkStartSec"), Def, Val, &FMurimHeroMovementConfig::WalkStartSec, 0.05,
		                 0.6, Def.WalkStartSec);
		CheckDoubleRange(*this, TEXT("HeroMove.JogStartSec"), Def, Val, &FMurimHeroMovementConfig::JogStartSec, 0.05,
		                 0.6, Def.JogStartSec);
		CheckDoubleRange(*this, TEXT("HeroMove.SprintStartSec"), Def, Val, &FMurimHeroMovementConfig::SprintStartSec,
		                 0.1, 0.8, Def.SprintStartSec);
		CheckDoubleRange(*this, TEXT("HeroMove.WalkStopSec"), Def, Val, &FMurimHeroMovementConfig::WalkStopSec, 0.05,
		                 0.6, Def.WalkStopSec);
		CheckDoubleRange(*this, TEXT("HeroMove.JogStopSec"), Def, Val, &FMurimHeroMovementConfig::JogStopSec, 0.05, 0.6,
		                 Def.JogStopSec);
		CheckDoubleRange(*this, TEXT("HeroMove.SprintStopSec"), Def, Val, &FMurimHeroMovementConfig::SprintStopSec,
		                 0.05, 0.6, Def.SprintStopSec);
		CheckDoubleRange(*this, TEXT("HeroMove.GaitChangeSec"), Def, Val, &FMurimHeroMovementConfig::GaitChangeSec, 0.2,
		                 0.4, Def.GaitChangeSec);
		CheckDoubleRange(*this, TEXT("HeroMove.PivotMinAngleDeg"), Def, Val,
		                 &FMurimHeroMovementConfig::PivotMinAngleDeg, 90.0, 170.0, Def.PivotMinAngleDeg);
		CheckDoubleRange(*this, TEXT("HeroMove.SprintReverseSec"), Def, Val,
		                 &FMurimHeroMovementConfig::SprintReverseSec, 0.4, 1.0, Def.SprintReverseSec);
		CheckDoubleRange(*this, TEXT("HeroMove.WalkTurnDegPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::WalkTurnDegPerSec, 90.0, 1440.0, Def.WalkTurnDegPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.JogTurnDegPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::JogTurnDegPerSec, 90.0, 1440.0, Def.JogTurnDegPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.SprintTurnDegPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::SprintTurnDegPerSec, 90.0, 1440.0, Def.SprintTurnDegPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.TorsoLeadSec"), Def, Val, &FMurimHeroMovementConfig::TorsoLeadSec, 0.0,
		                 0.4, Def.TorsoLeadSec);
		CheckDoubleRange(*this, TEXT("HeroMove.TorsoLeadMaxDeg"), Def, Val, &FMurimHeroMovementConfig::TorsoLeadMaxDeg,
		                 0.0, 60.0, Def.TorsoLeadMaxDeg);
		CheckDoubleRange(*this, TEXT("HeroMove.MaxStepHeightCm"), Def, Val, &FMurimHeroMovementConfig::MaxStepHeightCm,
		                 20.0, 45.0, Def.MaxStepHeightCm);
		CheckDoubleRange(*this, TEXT("HeroMove.MaxWalkableSlopeDeg"), Def, Val,
		                 &FMurimHeroMovementConfig::MaxWalkableSlopeDeg, 30.0, 60.0, Def.MaxWalkableSlopeDeg);
		CheckDoubleRange(*this, TEXT("HeroMove.JumpHeightCm"), Def, Val, &FMurimHeroMovementConfig::JumpHeightCm, 20.0,
		                 100.0, Def.JumpHeightCm);
		CheckDoubleRange(*this, TEXT("HeroMove.JumpAirTimeSec"), Def, Val, &FMurimHeroMovementConfig::JumpAirTimeSec,
		                 0.3, 1.2, Def.JumpAirTimeSec);
		CheckDoubleRange(*this, TEXT("HeroMove.JumpBufferSec"), Def, Val, &FMurimHeroMovementConfig::JumpBufferSec, 0.0,
		                 0.3, Def.JumpBufferSec);
		CheckDoubleRange(*this, TEXT("HeroMove.JumpCoyoteSec"), Def, Val, &FMurimHeroMovementConfig::JumpCoyoteSec, 0.0,
		                 0.3, Def.JumpCoyoteSec);
		CheckDoubleRange(*this, TEXT("HeroMove.AirControlCmPerSec2"), Def, Val,
		                 &FMurimHeroMovementConfig::AirControlCmPerSec2, 0.0, 2000.0, Def.AirControlCmPerSec2);
		CheckDoubleRange(*this, TEXT("HeroMove.LandSec"), Def, Val, &FMurimHeroMovementConfig::LandSec, 0.05, 0.4,
		                 Def.LandSec);
		CheckDoubleRange(*this, TEXT("HeroMove.StairWalkTreadsPerStep"), Def, Val,
		                 &FMurimHeroMovementConfig::StairWalkTreadsPerStep, 1.0, 3.0, Def.StairWalkTreadsPerStep);
		CheckDoubleRange(*this, TEXT("HeroMove.StairJogTreadsPerStep"), Def, Val,
		                 &FMurimHeroMovementConfig::StairJogTreadsPerStep, 1.0, 3.0, Def.StairJogTreadsPerStep);
		CheckDoubleRange(*this, TEXT("HeroMove.StairSprintTreadsPerStep"), Def, Val,
		                 &FMurimHeroMovementConfig::StairSprintTreadsPerStep, 1.0, 4.0, Def.StairSprintTreadsPerStep);
		CheckDoubleRange(*this, TEXT("HeroMove.StairWalkStepsPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::StairWalkStepsPerSec, 1.0, 3.0, Def.StairWalkStepsPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.StairJogStepsPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::StairJogStepsPerSec, 2.0, 4.0, Def.StairJogStepsPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.StairSprintStepsPerSec"), Def, Val,
		                 &FMurimHeroMovementConfig::StairSprintStepsPerSec, 2.5, 5.0, Def.StairSprintStepsPerSec);
		CheckDoubleRange(*this, TEXT("HeroMove.StairMinRiseCm"), Def, Val, &FMurimHeroMovementConfig::StairMinRiseCm,
		                 4.0, 15.0, Def.StairMinRiseCm);
		CheckDoubleRange(*this, TEXT("HeroMove.StairMaxRiseCm"), Def, Val, &FMurimHeroMovementConfig::StairMaxRiseCm,
		                 15.0, 30.0, Def.StairMaxRiseCm);
		CheckDoubleRange(*this, TEXT("HeroMove.StairMinTreadCm"), Def, Val, &FMurimHeroMovementConfig::StairMinTreadCm,
		                 10.0, 30.0, Def.StairMinTreadCm);
		CheckDoubleRange(*this, TEXT("HeroMove.StairMaxTreadCm"), Def, Val, &FMurimHeroMovementConfig::StairMaxTreadCm,
		                 30.0, 120.0, Def.StairMaxTreadCm);
		CheckDoubleRange(*this, TEXT("HeroMove.DoorReachCm"), Def, Val, &FMurimHeroMovementConfig::DoorReachCm, 100.0,
		                 600.0, Def.DoorReachCm);
		CheckVec3Finite(*this, TEXT("HeroMove.StartFeetCm"), Def, Val, &FMurimHeroMovementConfig::StartFeetCm,
		                Def.StartFeetCm);
		CheckDoubleRange(*this, TEXT("HeroMove.StartYawDeg"), Def, Val, &FMurimHeroMovementConfig::StartYawDeg, -360.0,
		                 360.0, Def.StartYawDeg);
	}

	// --- 2. ValidateHeroCameraConfig: custom valid, all 3 framings, scalar bounds, and FadeEndCm >= FadeStartCm ---
	{
		const FMurimHeroCameraConfig Def;
		FMurimHeroCameraConfig Custom = Def;
		Custom.FovDeg = 80.0;
		Custom.Explore.DistanceCm = 320.0;
		Custom.FadeStartCm = 80.0;
		Custom.FadeEndCm = 40.0;
		TestTrue(TEXT("HeroCam custom valid accepted"), MurimConfigValidator::ValidateHeroCameraConfig(Custom).bValid);
		TestEqual(TEXT("HeroCam custom FovDeg preserved"), Custom.FovDeg, 80.0, 1e-12);
		TestEqual(TEXT("HeroCam custom FadeEndCm preserved"), Custom.FadeEndCm, 40.0, 1e-12);

		FMurimHeroCameraConfig BadSchema = Custom;
		BadSchema.SchemaVersion = 0;
		TestFalse(TEXT("HeroCam bad schema rejected"),
		          MurimConfigValidator::ValidateHeroCameraConfig(BadSchema).bValid);
		TestEqual(TEXT("HeroCam bad schema resets whole struct"), BadSchema.FovDeg, Def.FovDeg, 1e-12);

		auto Val = MurimConfigValidator::ValidateHeroCameraConfig;

		// Explore, Sprint, and Room framing checks (all 4 fields each).
		auto CheckFraming = [&](const TCHAR* Prefix, FMurimHeroCameraFraming FMurimHeroCameraConfig::*FramingPtr)
		{
			auto CheckField = [&](const TCHAR* FieldName, double FMurimHeroCameraFraming::*ScalarPtr, double MinV,
			                      double MaxV)
			{
				FMurimHeroCameraConfig AtMin = Def;
				(AtMin.*FramingPtr).*ScalarPtr = MinV;
				TestTrue(*FString::Printf(TEXT("%s.%s min accepted"), Prefix, FieldName), Val(AtMin).bValid);
				FMurimHeroCameraConfig AtMax = Def;
				(AtMax.*FramingPtr).*ScalarPtr = MaxV;
				TestTrue(*FString::Printf(TEXT("%s.%s max accepted"), Prefix, FieldName), Val(AtMax).bValid);
				FMurimHeroCameraConfig Below = Def;
				(Below.*FramingPtr).*ScalarPtr = MinV - 0.1;
				TestFalse(*FString::Printf(TEXT("%s.%s below min rejected"), Prefix, FieldName), Val(Below).bValid);
				TestEqual(*FString::Printf(TEXT("%s.%s below min resets"), Prefix, FieldName),
				          (Below.*FramingPtr).*ScalarPtr, (Def.*FramingPtr).*ScalarPtr, 1e-12);
				FMurimHeroCameraConfig Above = Def;
				(Above.*FramingPtr).*ScalarPtr = MaxV + 0.1;
				TestFalse(*FString::Printf(TEXT("%s.%s above max rejected"), Prefix, FieldName), Val(Above).bValid);
				FMurimHeroCameraConfig WithNaN = Def;
				(WithNaN.*FramingPtr).*ScalarPtr = QuietNaN;
				TestFalse(*FString::Printf(TEXT("%s.%s NaN rejected"), Prefix, FieldName), Val(WithNaN).bValid);
			};
			CheckField(TEXT("DistanceCm"), &FMurimHeroCameraFraming::DistanceCm, 150.0,
			           Def.MaxDistanceCm - Def.MaxTrailCm);
			CheckField(TEXT("SideOffsetCm"), &FMurimHeroCameraFraming::SideOffsetCm, 0.0, 120.0);
			CheckField(TEXT("FollowHeightCm"), &FMurimHeroCameraFraming::FollowHeightCm, 100.0, 170.0);
			CheckField(TEXT("RestPitchDeg"), &FMurimHeroCameraFraming::RestPitchDeg, -20.0, 10.0);
		};
		CheckFraming(TEXT("HeroCam.Explore"), &FMurimHeroCameraConfig::Explore);
		CheckFraming(TEXT("HeroCam.Sprint"), &FMurimHeroCameraConfig::Sprint);
		CheckFraming(TEXT("HeroCam.Room"), &FMurimHeroCameraConfig::Room);

		CheckDoubleRange(*this, TEXT("HeroCam.FovDeg"), Def, Val, &FMurimHeroCameraConfig::FovDeg, Def.MinFovDeg,
		                 Def.MaxFovDeg, Def.FovDeg);
		CheckDoubleRange(*this, TEXT("HeroCam.MinFovDeg"), Def, Val, &FMurimHeroCameraConfig::MinFovDeg, 50.0, 75.0,
		                 Def.MinFovDeg);
		CheckDoubleRange(*this, TEXT("HeroCam.MaxFovDeg"), Def, Val, &FMurimHeroCameraConfig::MaxFovDeg, 75.0, 110.0,
		                 Def.MaxFovDeg);
		CheckDoubleRange(*this, TEXT("HeroCam.MinPitchDeg"), Def, Val, &FMurimHeroCameraConfig::MinPitchDeg, -89.0,
		                 -30.0, Def.MinPitchDeg);
		CheckDoubleRange(*this, TEXT("HeroCam.MaxPitchDeg"), Def, Val, &FMurimHeroCameraConfig::MaxPitchDeg, 20.0, 89.0,
		                 Def.MaxPitchDeg);
		CheckDoubleRange(*this, TEXT("HeroCam.MouseDegPerCount"), Def, Val, &FMurimHeroCameraConfig::MouseDegPerCount,
		                 0.01, 5.0, Def.MouseDegPerCount);
		CheckDoubleRange(*this, TEXT("HeroCam.MaxTrailCm"), Def, Val, &FMurimHeroCameraConfig::MaxTrailCm, 0.0, 100.0,
		                 Def.MaxTrailCm);

		FMurimHeroCameraConfig ShortFrames = Def;
		ShortFrames.Explore.DistanceCm = 200.0;
		ShortFrames.Sprint.DistanceCm = 200.0;
		ShortFrames.Room.DistanceCm = 200.0;
		CheckDoubleRange(*this, TEXT("HeroCam.MaxDistanceCm"), ShortFrames, Val, &FMurimHeroCameraConfig::MaxDistanceCm,
		                 300.0, 600.0, Def.MaxDistanceCm);

		CheckDoubleRange(*this, TEXT("HeroCam.MinDistanceScale"), Def, Val, &FMurimHeroCameraConfig::MinDistanceScale,
		                 0.5, 1.0, Def.MinDistanceScale);
		CheckDoubleRange(*this, TEXT("HeroCam.MaxDistanceScale"), Def, Val, &FMurimHeroCameraConfig::MaxDistanceScale,
		                 1.0, 1.5, Def.MaxDistanceScale);
		CheckDoubleRange(*this, TEXT("HeroCam.DistanceChangeSec"), Def, Val, &FMurimHeroCameraConfig::DistanceChangeSec,
		                 0.6, 0.8, Def.DistanceChangeSec);
		CheckDoubleRange(*this, TEXT("HeroCam.DistanceReverseWaitSec"), Def, Val,
		                 &FMurimHeroCameraConfig::DistanceReverseWaitSec, 0.0, 2.0, Def.DistanceReverseWaitSec);
		CheckDoubleRange(*this, TEXT("HeroCam.ProbeRadiusCm"), Def, Val, &FMurimHeroCameraConfig::ProbeRadiusCm, 17.0,
		                 20.0, Def.ProbeRadiusCm);
		CheckDoubleRange(*this, TEXT("HeroCam.ClearWaitSec"), Def, Val, &FMurimHeroCameraConfig::ClearWaitSec, 0.0, 1.0,
		                 Def.ClearWaitSec);
		CheckDoubleRange(*this, TEXT("HeroCam.ReturnSec"), Def, Val, &FMurimHeroCameraConfig::ReturnSec, 0.1, 2.0,
		                 Def.ReturnSec);
		CheckDoubleRange(*this, TEXT("HeroCam.CloseDistanceCm"), Def, Val, &FMurimHeroCameraConfig::CloseDistanceCm,
		                 80.0, 250.0, Def.CloseDistanceCm);
		CheckDoubleRange(*this, TEXT("HeroCam.CloseFollowHeightCm"), Def, Val,
		                 &FMurimHeroCameraConfig::CloseFollowHeightCm, 120.0, 170.0, Def.CloseFollowHeightCm);
		CheckDoubleRange(*this, TEXT("HeroCam.FadeStartCm"), Def, Val, &FMurimHeroCameraConfig::FadeStartCm, 50.0,
		                 150.0, Def.FadeStartCm);
		CheckDoubleRange(*this, TEXT("HeroCam.FadeEndCm"), Def, Val, &FMurimHeroCameraConfig::FadeEndCm, 20.0, 90.0,
		                 Def.FadeEndCm);
		CheckDoubleRange(*this, TEXT("HeroCam.FollowLateralLagSec"), Def, Val,
		                 &FMurimHeroCameraConfig::FollowLateralLagSec, 0.0, 0.2, Def.FollowLateralLagSec);
		CheckDoubleRange(*this, TEXT("HeroCam.FollowVerticalLagSec"), Def, Val,
		                 &FMurimHeroCameraConfig::FollowVerticalLagSec, 0.0, 0.4, Def.FollowVerticalLagSec);
		CheckDoubleRange(*this, TEXT("HeroCam.RecenterWaitSec"), Def, Val, &FMurimHeroCameraConfig::RecenterWaitSec,
		                 1.5, 5.0, Def.RecenterWaitSec);
		CheckDoubleRange(*this, TEXT("HeroCam.RecenterDegPerSec"), Def, Val, &FMurimHeroCameraConfig::RecenterDegPerSec,
		                 5.0, 90.0, Def.RecenterDegPerSec);
		CheckDoubleRange(*this, TEXT("HeroCam.ShoulderSwapSec"), Def, Val, &FMurimHeroCameraConfig::ShoulderSwapSec,
		                 0.1, 1.5, Def.ShoulderSwapSec);

		// Strict FadeEndCm < FadeStartCm invariant (kills >= vs > mutation and rejects inverted fades).
		FMurimHeroCameraConfig FadeJustValid = Def;
		FadeJustValid.FadeStartCm = 50.0;
		FadeJustValid.FadeEndCm = 49.9;
		TestTrue(TEXT("HeroCam FadeEndCm < FadeStartCm (49.9 < 50.0) accepted"), Val(FadeJustValid).bValid);
		TestEqual(TEXT("HeroCam FadeEndCm 49.9 preserved"), FadeJustValid.FadeEndCm, 49.9, 1e-12);

		FMurimHeroCameraConfig FadeEqual = Def;
		FadeEqual.FadeStartCm = 50.0;
		FadeEqual.FadeEndCm = 50.0;
		TestFalse(TEXT("HeroCam FadeEndCm == FadeStartCm (50 == 50) rejected"), Val(FadeEqual).bValid);
		TestEqual(TEXT("HeroCam equal fade resets FadeStartCm to 100"), FadeEqual.FadeStartCm, Def.FadeStartCm, 1e-12);
		TestEqual(TEXT("HeroCam equal fade resets FadeEndCm to 45"), FadeEqual.FadeEndCm, Def.FadeEndCm, 1e-12);

		FMurimHeroCameraConfig FadeInverted = Def;
		FadeInverted.FadeStartCm = 50.0;
		FadeInverted.FadeEndCm = 90.0;
		TestFalse(TEXT("HeroCam inverted FadeEndCm > FadeStartCm (90 > 50) rejected"), Val(FadeInverted).bValid);
		TestEqual(TEXT("HeroCam inverted fade resets FadeEndCm to 45"), FadeInverted.FadeEndCm, Def.FadeEndCm, 1e-12);
	}

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimConfigWeatherAndDoorTest,
                                 "MurimCore.Config.WeatherMarkovRatesTintsAndDoorVariants",
                                 MurimConfigValidatorTests::GMurimConfigTestFlags)

bool FMurimConfigWeatherAndDoorTest::RunTest(const FString& Parameters)
{
	using namespace MurimConfigValidatorTests;
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();
	const double PosInf = std::numeric_limits<double>::infinity();

	// --- 1. WeatherConfig ---
	{
		const FMurimWeatherConfig Def;
		auto Val = MurimConfigValidator::ValidateWeatherConfig;

		FMurimWeatherConfig Custom = Def;
		Custom.CloudTargetClear = 0.2;
		Custom.WindCycleTicks = 50000;
		TestTrue(TEXT("Weather custom valid accepted"), Val(Custom).bValid);
		TestEqual(TEXT("Weather custom CloudTargetClear preserved"), Custom.CloudTargetClear, 0.2, 1e-12);

		FMurimWeatherConfig BadSchema = Custom;
		BadSchema.SchemaVersion = 2;
		TestFalse(TEXT("Weather bad schema rejected"), Val(BadSchema).bValid);
		TestEqual(TEXT("Weather bad schema resets whole struct"), BadSchema.CloudTargetClear, Def.CloudTargetClear,
		          1e-12);

		// Top-level integer ranges.
		CheckIntRange(*this, TEXT("Weather.InitialClearTicks"), Def, Val, &FMurimWeatherConfig::InitialClearTicks, 0,
		              200000, Def.InitialClearTicks);
		FMurimWeatherConfig HighMaxHold = Def;
		HighMaxHold.MaxHoldTicks = 200000;
		CheckIntRange(*this, TEXT("Weather.MinHoldTicks"), HighMaxHold, Val, &FMurimWeatherConfig::MinHoldTicks, 1,
		              200000, Def.MinHoldTicks);
		CheckIntRange(*this, TEXT("Weather.MaxHoldTicks"), Def, Val, &FMurimWeatherConfig::MaxHoldTicks,
		              Def.MinHoldTicks, 400000, Def.MaxHoldTicks);
		CheckIntRange(*this, TEXT("Weather.WeatherBlendTicks"), Def, Val, &FMurimWeatherConfig::WeatherBlendTicks, 1,
		              20000, Def.WeatherBlendTicks);
		CheckIntRange(*this, TEXT("Weather.PassTimeQuantumTicks"), Def, Val, &FMurimWeatherConfig::PassTimeQuantumTicks,
		              1, 2000, Def.PassTimeQuantumTicks);

		// Markov matrix: every failure branch (Prob < 0, Prob > 1, NaN, +Inf, RowSum < 0.9999, > 1.0001, non-winter
		// Snow > 0, winter Rain > 0) plus valid boundary row sums.
		FMurimWeatherConfig RowSumLowOk = Def;
		RowSumLowOk.MarkovTransitions[0][0][0] = 0.39995; // RowSum = 0.99995 in [0.9999, 1.0001]
		TestTrue(TEXT("Weather Markov RowSum 0.99995 accepted"), Val(RowSumLowOk).bValid);
		FMurimWeatherConfig RowSumHighOk = Def;
		RowSumHighOk.MarkovTransitions[0][0][0] = 0.40005; // RowSum = 1.00005 in [0.9999, 1.0001]
		TestTrue(TEXT("Weather Markov RowSum 1.00005 accepted"), Val(RowSumHighOk).bValid);

		FMurimWeatherConfig MarkovNeg = Def;
		MarkovNeg.MarkovTransitions[0][0][0] = -0.10;
		MarkovNeg.MarkovTransitions[0][0][1] = 0.80;
		TestFalse(TEXT("Weather Markov negative entry rejected"), Val(MarkovNeg).bValid);

		FMurimWeatherConfig MarkovOverOne = Def;
		MarkovOverOne.MarkovTransitions[0][0][0] = 1.05;
		TestFalse(TEXT("Weather Markov > 1 entry rejected"), Val(MarkovOverOne).bValid);

		FMurimWeatherConfig MarkovNaN = Def;
		MarkovNaN.MarkovTransitions[1][2][1] = QuietNaN;
		TestFalse(TEXT("Weather Markov NaN entry rejected"), Val(MarkovNaN).bValid);

		FMurimWeatherConfig MarkovInf = Def;
		MarkovInf.MarkovTransitions[2][1][0] = PosInf;
		TestFalse(TEXT("Weather Markov +Inf entry rejected"), Val(MarkovInf).bValid);

		FMurimWeatherConfig MarkovSumLow = Def;
		MarkovSumLow.MarkovTransitions[0][0][0] = 0.399; // RowSum = 0.999 < 0.9999
		TestFalse(TEXT("Weather Markov RowSum < 0.9999 rejected"), Val(MarkovSumLow).bValid);

		FMurimWeatherConfig MarkovSumHigh = Def;
		MarkovSumHigh.MarkovTransitions[0][0][0] = 0.401; // RowSum = 1.001 > 1.0001
		TestFalse(TEXT("Weather Markov RowSum > 1.0001 rejected"), Val(MarkovSumHigh).bValid);

		for (int32 WarmSeason = 0; WarmSeason < 3; ++WarmSeason)
		{
			FMurimWeatherConfig NonWinterSnow = Def;
			NonWinterSnow.MarkovTransitions[WarmSeason][0][0] = 0.40;
			NonWinterSnow.MarkovTransitions[WarmSeason][0][1] = 0.30;
			NonWinterSnow.MarkovTransitions[WarmSeason][0][2] = 0.20;
			NonWinterSnow.MarkovTransitions[WarmSeason][0][3] = 0.10;
			TestFalse(*FString::Printf(TEXT("Weather non-winter season %d Snow>0 rejected"), WarmSeason),
			          Val(NonWinterSnow).bValid);
		}

		FMurimWeatherConfig WinterRain = Def;
		WinterRain.MarkovTransitions[3][0][0] = 0.30;
		WinterRain.MarkovTransitions[3][0][1] = 0.30;
		WinterRain.MarkovTransitions[3][0][2] = 0.10;
		WinterRain.MarkovTransitions[3][0][3] = 0.30;
		TestFalse(TEXT("Weather winter Rain>0 rejected"), Val(WinterRain).bValid);

		// Rates, curves, mist, wind, solar bounds.
		constexpr double MinRate = 1e-5;
		CheckDoubleRange(*this, TEXT("Weather.CloudTargetClear"), Def, Val, &FMurimWeatherConfig::CloudTargetClear, 0.0,
		                 1.0, Def.CloudTargetClear);
		CheckDoubleRange(*this, TEXT("Weather.CloudTargetOvercast"), Def, Val,
		                 &FMurimWeatherConfig::CloudTargetOvercast, 0.0, 1.0, Def.CloudTargetOvercast);
		CheckDoubleRange(*this, TEXT("Weather.CloudSlewPerTick"), Def, Val, &FMurimWeatherConfig::CloudSlewPerTick,
		                 MinRate, 1.0, Def.CloudSlewPerTick);
		CheckDoubleRange(*this, TEXT("Weather.WetnessGainRainPerTick"), Def, Val,
		                 &FMurimWeatherConfig::WetnessGainRainPerTick, MinRate, 1.0, Def.WetnessGainRainPerTick);
		CheckDoubleRange(*this, TEXT("Weather.WetnessLossClearPerTick"), Def, Val,
		                 &FMurimWeatherConfig::WetnessLossClearPerTick, MinRate, 1.0, Def.WetnessLossClearPerTick);
		CheckDoubleRange(*this, TEXT("Weather.WetnessLossMistPerTick"), Def, Val,
		                 &FMurimWeatherConfig::WetnessLossMistPerTick, MinRate, 1.0, Def.WetnessLossMistPerTick);
		CheckDoubleRange(*this, TEXT("Weather.WetnessLossWinterPerTick"), Def, Val,
		                 &FMurimWeatherConfig::WetnessLossWinterPerTick, MinRate, 1.0, Def.WetnessLossWinterPerTick);
		CheckDoubleRange(*this, TEXT("Weather.PuddleGainRainPerTick"), Def, Val,
		                 &FMurimWeatherConfig::PuddleGainRainPerTick, MinRate, 1.0, Def.PuddleGainRainPerTick);
		CheckDoubleRange(*this, TEXT("Weather.PuddleLossClearPerTick"), Def, Val,
		                 &FMurimWeatherConfig::PuddleLossClearPerTick, MinRate, 1.0, Def.PuddleLossClearPerTick);
		CheckDoubleRange(*this, TEXT("Weather.PuddleLossMistPerTick"), Def, Val,
		                 &FMurimWeatherConfig::PuddleLossMistPerTick, MinRate, 1.0, Def.PuddleLossMistPerTick);
		CheckDoubleRange(*this, TEXT("Weather.PuddleLossWinterPerTick"), Def, Val,
		                 &FMurimWeatherConfig::PuddleLossWinterPerTick, MinRate, 1.0, Def.PuddleLossWinterPerTick);
		CheckDoubleRange(*this, TEXT("Weather.PuddleMinWetness"), Def, Val, &FMurimWeatherConfig::PuddleMinWetness, 0.0,
		                 1.0, Def.PuddleMinWetness);
		CheckDoubleRange(*this, TEXT("Weather.SnowGainPerTick"), Def, Val, &FMurimWeatherConfig::SnowGainPerTick,
		                 MinRate, 1.0, Def.SnowGainPerTick);
		CheckDoubleRange(*this, TEXT("Weather.SnowWinterAmbientFloorMax"), Def, Val,
		                 &FMurimWeatherConfig::SnowWinterAmbientFloorMax, 0.0, 1.0, Def.SnowWinterAmbientFloorMax);
		CheckDoubleRange(*this, TEXT("Weather.SnowWinterAmbientRampDays"), Def, Val,
		                 &FMurimWeatherConfig::SnowWinterAmbientRampDays, 0.1, 6.0, Def.SnowWinterAmbientRampDays);
		CheckDoubleRange(*this, TEXT("Weather.SnowMeltPerTick"), Def, Val, &FMurimWeatherConfig::SnowMeltPerTick,
		                 MinRate, 1.0, Def.SnowMeltPerTick);
		CheckDoubleRange(*this, TEXT("Weather.FrostWinterRampDays"), Def, Val,
		                 &FMurimWeatherConfig::FrostWinterRampDays, 0.1, 6.0, Def.FrostWinterRampDays);
		CheckDoubleRange(*this, TEXT("Weather.FrostSpringMeltDays"), Def, Val,
		                 &FMurimWeatherConfig::FrostSpringMeltDays, 0.1, 6.0, Def.FrostSpringMeltDays);
		CheckDoubleRange(*this, TEXT("Weather.BarenessAutumnStartDay"), Def, Val,
		                 &FMurimWeatherConfig::BarenessAutumnStartDay, 0.0, 6.0, Def.BarenessAutumnStartDay);
		CheckDoubleRange(*this, TEXT("Weather.BarenessWinterEndDay"), Def, Val,
		                 &FMurimWeatherConfig::BarenessWinterEndDay, 0.1, 6.0, Def.BarenessWinterEndDay);
		CheckDoubleRange(*this, TEXT("Weather.BarenessSpringRecoverDays"), Def, Val,
		                 &FMurimWeatherConfig::BarenessSpringRecoverDays, 0.1, 6.0, Def.BarenessSpringRecoverDays);

		// Monotone BlossomSpring* chain.
		FMurimWeatherConfig BlossomCollapsed = Def;
		BlossomCollapsed.BlossomSpringRampStartDay = 2.0;
		BlossomCollapsed.BlossomSpringFullStartDay = 2.0;
		BlossomCollapsed.BlossomSpringFadeStartDay = 2.0;
		BlossomCollapsed.BlossomSpringFadeEndDay = 2.0;
		TestTrue(TEXT("Weather collapsed monotone BlossomSpring* accepted"), Val(BlossomCollapsed).bValid);

		FMurimWeatherConfig BlossomBad1 = Def;
		BlossomBad1.BlossomSpringFullStartDay = BlossomBad1.BlossomSpringRampStartDay - 0.1;
		TestFalse(TEXT("Weather Blossom Full < Ramp rejected"), Val(BlossomBad1).bValid);
		FMurimWeatherConfig BlossomBad2 = Def;
		BlossomBad2.BlossomSpringFadeStartDay = BlossomBad2.BlossomSpringFullStartDay - 0.1;
		TestFalse(TEXT("Weather Blossom FadeStart < Full rejected"), Val(BlossomBad2).bValid);
		FMurimWeatherConfig BlossomBad3 = Def;
		BlossomBad3.BlossomSpringFadeEndDay = BlossomBad3.BlossomSpringFadeStartDay - 0.1;
		TestFalse(TEXT("Weather Blossom FadeEnd < FadeStart rejected"), Val(BlossomBad3).bValid);
		FMurimWeatherConfig BlossomNegRamp = Def;
		BlossomNegRamp.BlossomSpringRampStartDay = -0.1;
		TestFalse(TEXT("Weather Blossom RampStart < 0 rejected"), Val(BlossomNegRamp).bValid);
		FMurimWeatherConfig BlossomOverEnd = Def;
		BlossomOverEnd.BlossomSpringFadeEndDay = 6.1;
		TestFalse(TEXT("Weather Blossom FadeEnd > 6 rejected"), Val(BlossomOverEnd).bValid);

		CheckDoubleRange(*this, TEXT("Weather.MistTargetClear"), Def, Val, &FMurimWeatherConfig::MistTargetClear, 0.0,
		                 1.0, Def.MistTargetClear);
		CheckDoubleRange(*this, TEXT("Weather.MistTargetOvercast"), Def, Val, &FMurimWeatherConfig::MistTargetOvercast,
		                 0.0, 1.0, Def.MistTargetOvercast);
		CheckDoubleRange(*this, TEXT("Weather.MistTargetRain"), Def, Val, &FMurimWeatherConfig::MistTargetRain, 0.0,
		                 1.0, Def.MistTargetRain);
		CheckDoubleRange(*this, TEXT("Weather.MistTargetSnow"), Def, Val, &FMurimWeatherConfig::MistTargetSnow, 0.0,
		                 1.0, Def.MistTargetSnow);
		CheckDoubleRange(*this, TEXT("Weather.MistSlewPerTick"), Def, Val, &FMurimWeatherConfig::MistSlewPerTick,
		                 MinRate, 1.0, Def.MistSlewPerTick);
		CheckDoubleRange(*this, TEXT("Weather.MorningMistSlewPerTick"), Def, Val,
		                 &FMurimWeatherConfig::MorningMistSlewPerTick, MinRate, 1.0, Def.MorningMistSlewPerTick);
		CheckDoubleRange(*this, TEXT("Weather.SunbeamSlewPerTick"), Def, Val, &FMurimWeatherConfig::SunbeamSlewPerTick,
		                 MinRate, 1.0, Def.SunbeamSlewPerTick);
		CheckDoubleRange(*this, TEXT("Weather.AmbientSlewPerTick"), Def, Val, &FMurimWeatherConfig::AmbientSlewPerTick,
		                 MinRate, 1.0, Def.AmbientSlewPerTick);
		CheckDoubleRange(*this, TEXT("Weather.WindTargetClear"), Def, Val, &FMurimWeatherConfig::WindTargetClear, 0.0,
		                 1.0, Def.WindTargetClear);
		CheckDoubleRange(*this, TEXT("Weather.WindTargetOvercast"), Def, Val, &FMurimWeatherConfig::WindTargetOvercast,
		                 0.0, 1.0, Def.WindTargetOvercast);
		CheckDoubleRange(*this, TEXT("Weather.WindTargetRain"), Def, Val, &FMurimWeatherConfig::WindTargetRain, 0.0,
		                 1.0, Def.WindTargetRain);
		CheckDoubleRange(*this, TEXT("Weather.WindTargetSnow"), Def, Val, &FMurimWeatherConfig::WindTargetSnow, 0.0,
		                 1.0, Def.WindTargetSnow);
		CheckDoubleRange(*this, TEXT("Weather.WindSlewPerTick"), Def, Val, &FMurimWeatherConfig::WindSlewPerTick,
		                 MinRate, 1.0, Def.WindSlewPerTick);
		CheckDoubleRange(*this, TEXT("Weather.WindTimeBaseScale"), Def, Val, &FMurimWeatherConfig::WindTimeBaseScale,
		                 0.0, 10.0, Def.WindTimeBaseScale);
		CheckDoubleRange(*this, TEXT("Weather.WindTimeStrengthScale"), Def, Val,
		                 &FMurimWeatherConfig::WindTimeStrengthScale, 0.0, 10.0, Def.WindTimeStrengthScale);
		CheckDoubleRange(*this, TEXT("Weather.WindGustBaseScale"), Def, Val, &FMurimWeatherConfig::WindGustBaseScale,
		                 0.0, 10.0, Def.WindGustBaseScale);
		CheckDoubleRange(*this, TEXT("Weather.WindGustWaveScale"), Def, Val, &FMurimWeatherConfig::WindGustWaveScale,
		                 0.0, 10.0, Def.WindGustWaveScale);
		CheckDoubleRange(*this, TEXT("Weather.WindPrevailingX"), Def, Val, &FMurimWeatherConfig::WindPrevailingX, -1.0,
		                 1.0, Def.WindPrevailingX);
		CheckDoubleRange(*this, TEXT("Weather.WindPrevailingY"), Def, Val, &FMurimWeatherConfig::WindPrevailingY, -1.0,
		                 1.0, Def.WindPrevailingY);
		CheckDoubleRange(*this, TEXT("Weather.WindOscillationDeg"), Def, Val, &FMurimWeatherConfig::WindOscillationDeg,
		                 0.0, 180.0, Def.WindOscillationDeg);
		CheckIntRange(*this, TEXT("Weather.WindCycleTicks"), Def, Val, &FMurimWeatherConfig::WindCycleTicks, 100,
		              1000000, Def.WindCycleTicks);
		CheckDoubleRange(*this, TEXT("Weather.AutumnLeafMaxWetness"), Def, Val,
		                 &FMurimWeatherConfig::AutumnLeafMaxWetness, 0.0, 1.0, Def.AutumnLeafMaxWetness);
		CheckDoubleRange(*this, TEXT("Weather.SolarLateralTiltBase"), Def, Val,
		                 &FMurimWeatherConfig::SolarLateralTiltBase, 0.25, 1.25, Def.SolarLateralTiltBase);
		CheckDoubleRange(*this, TEXT("Weather.SolarLateralTiltSeasonDelta"), Def, Val,
		                 &FMurimWeatherConfig::SolarLateralTiltSeasonDelta, -0.35, 0.35,
		                 Def.SolarLateralTiltSeasonDelta);

		CheckColorUnit(*this, TEXT("Weather.SeasonalTintSpring"), &FMurimWeatherConfig::SeasonalTintSpring,
		               Def.SeasonalTintSpring);
		CheckColorUnit(*this, TEXT("Weather.SeasonalTintSummer"), &FMurimWeatherConfig::SeasonalTintSummer,
		               Def.SeasonalTintSummer);
		CheckColorUnit(*this, TEXT("Weather.SeasonalTintAutumn"), &FMurimWeatherConfig::SeasonalTintAutumn,
		               Def.SeasonalTintAutumn);
		CheckColorUnit(*this, TEXT("Weather.SeasonalTintWinter"), &FMurimWeatherConfig::SeasonalTintWinter,
		               Def.SeasonalTintWinter);
	}

	// --- 2. DoorConfig: custom valid preservation, bad schema, and every field across Variants[0..3] ---
	{
		const FMurimDoorConfig Def;
		FMurimDoorConfig Custom = Def;
		Custom.Variants[0].DurationSec = 0.80;
		Custom.Variants[2].SlideDistanceCm = 200.0;
		Custom.Variants[3].ClearHeightCm = 350.0;
		TestTrue(TEXT("Door custom valid accepted"), MurimConfigValidator::ValidateDoorConfig(Custom).bValid);
		TestEqual(TEXT("Door custom Variants[0].DurationSec preserved"), Custom.Variants[0].DurationSec, 0.80, 1e-12);
		TestEqual(TEXT("Door custom Variants[2].SlideDistanceCm preserved"), Custom.Variants[2].SlideDistanceCm, 200.0,
		          1e-12);

		FMurimDoorConfig BadSchema = Custom;
		BadSchema.SchemaVersion = 2;
		TestFalse(TEXT("Door bad schema rejected"), MurimConfigValidator::ValidateDoorConfig(BadSchema).bValid);
		TestEqual(TEXT("Door bad schema resets whole struct"), BadSchema.Variants[0].DurationSec,
		          Def.Variants[0].DurationSec, 1e-12);

		for (int32 VIdx = 0; VIdx < 4; ++VIdx)
		{
			auto CheckDoorField = [&](const TCHAR* FieldName, double FMurimDoorVariantConfig::*ScalarPtr, double MinV,
			                          double MaxV)
			{
				FMurimDoorConfig AtMin = Def;
				AtMin.Variants[VIdx].*ScalarPtr = MinV;
				TestTrue(*FString::Printf(TEXT("Door[%d].%s min accepted"), VIdx, FieldName),
				         MurimConfigValidator::ValidateDoorConfig(AtMin).bValid);

				FMurimDoorConfig AtMax = Def;
				AtMax.Variants[VIdx].*ScalarPtr = MaxV;
				TestTrue(*FString::Printf(TEXT("Door[%d].%s max accepted"), VIdx, FieldName),
				         MurimConfigValidator::ValidateDoorConfig(AtMax).bValid);

				FMurimDoorConfig Below = Custom;
				Below.Variants[VIdx].*ScalarPtr = MinV - 0.01;
				TestFalse(*FString::Printf(TEXT("Door[%d].%s below min rejected"), VIdx, FieldName),
				          MurimConfigValidator::ValidateDoorConfig(Below).bValid);
				TestEqual(*FString::Printf(TEXT("Door[%d].%s failure resets entire config"), VIdx, FieldName),
				          Below.Variants[0].DurationSec, Def.Variants[0].DurationSec, 1e-12);

				FMurimDoorConfig Above = Def;
				Above.Variants[VIdx].*ScalarPtr = MaxV + 0.01;
				TestFalse(*FString::Printf(TEXT("Door[%d].%s above max rejected"), VIdx, FieldName),
				          MurimConfigValidator::ValidateDoorConfig(Above).bValid);

				FMurimDoorConfig WithNaN = Def;
				WithNaN.Variants[VIdx].*ScalarPtr = QuietNaN;
				TestFalse(*FString::Printf(TEXT("Door[%d].%s NaN rejected"), VIdx, FieldName),
				          MurimConfigValidator::ValidateDoorConfig(WithNaN).bValid);
			};

			CheckDoorField(TEXT("DurationSec"), &FMurimDoorVariantConfig::DurationSec, 0.05, 10.0);
			CheckDoorField(TEXT("OpenAngleDeg"), &FMurimDoorVariantConfig::OpenAngleDeg, 0.0, 180.0);
			CheckDoorField(TEXT("SlideDistanceCm"), &FMurimDoorVariantConfig::SlideDistanceCm, 0.0, 500.0);
			CheckDoorField(TEXT("ClearWidthCm"), &FMurimDoorVariantConfig::ClearWidthCm, 160.0, 1000.0);
			CheckDoorField(TEXT("ClearHeightCm"), &FMurimDoorVariantConfig::ClearHeightCm, 245.0, 1000.0);
		}
	}

	return !HasAnyErrors();
}

#endif
