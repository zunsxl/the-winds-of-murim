#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Math/UnrealMathUtility.h"
#include "Misc/AutomationTest.h"
#include "MurimCoreMath.h"
#include <limits>

namespace MurimCoreMathTests
{
constexpr EAutomationTestFlags GMathTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
} // namespace MurimCoreMathTests

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreMathScalarTest, "MurimCore.Math.ScalarClampLerpStepDampAndMove",
                                 MurimCoreMathTests::GMathTestFlags)

bool FMurimCoreMathScalarTest::RunTest(const FString& Parameters)
{
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();
	const double PosInf = std::numeric_limits<double>::infinity();
	const double NegInf = -std::numeric_limits<double>::infinity();
	const float QuietNaNF = std::numeric_limits<float>::quiet_NaN();
	const float PosInfF = std::numeric_limits<float>::infinity();
	const float NegInfF = -std::numeric_limits<float>::infinity();

	// 1. Clamp: interior, boundaries, out-of-range, equal bounds, inverted bounds, and non-finite guards.
	TestEqual(TEXT("Clamp interior positive"), MurimCoreMath::Clamp(5.0, 0.0, 10.0), 5.0);
	TestEqual(TEXT("Clamp interior negative"), MurimCoreMath::Clamp(-2.5, -5.0, -1.0), -2.5);
	TestEqual(TEXT("Clamp exact min"), MurimCoreMath::Clamp(0.0, 0.0, 10.0), 0.0);
	TestEqual(TEXT("Clamp exact max"), MurimCoreMath::Clamp(10.0, 0.0, 10.0), 10.0);
	TestEqual(TEXT("Clamp below min"), MurimCoreMath::Clamp(-0.001, 0.0, 10.0), 0.0);
	TestEqual(TEXT("Clamp above max"), MurimCoreMath::Clamp(10.001, 0.0, 10.0), 10.0);
	TestEqual(TEXT("Clamp collapsed range below"), MurimCoreMath::Clamp(1.0, 3.0, 3.0), 3.0);
	TestEqual(TEXT("Clamp collapsed range equal"), MurimCoreMath::Clamp(3.0, 3.0, 3.0), 3.0);
	TestEqual(TEXT("Clamp collapsed range above"), MurimCoreMath::Clamp(5.0, 3.0, 3.0), 3.0);
	TestEqual(TEXT("Clamp NaN returns MinValue"), MurimCoreMath::Clamp(QuietNaN, 2.0, 10.0), 2.0);
	TestEqual(TEXT("Clamp +Inf returns MaxValue"), MurimCoreMath::Clamp(PosInf, 2.0, 10.0), 10.0);
	TestEqual(TEXT("Clamp -Inf returns MinValue"), MurimCoreMath::Clamp(NegInf, 2.0, 10.0), 2.0);
	TestEqual(TEXT("Clamp inverted Min>Max value below Min"), MurimCoreMath::Clamp(5.0, 10.0, 2.0), 10.0);
	TestEqual(TEXT("Clamp inverted Min>Max value equal Min"), MurimCoreMath::Clamp(10.0, 10.0, 2.0), 2.0);
	TestEqual(TEXT("Clamp inverted Min>Max value above Min"), MurimCoreMath::Clamp(15.0, 10.0, 2.0), 2.0);

	// 2. Lerp: endpoints, midpoint, quarter, reversed endpoints, extrapolation, NaN.
	TestEqual(TEXT("Lerp alpha 0"), MurimCoreMath::Lerp(10.0, 20.0, 0.0), 10.0);
	TestEqual(TEXT("Lerp alpha 0.25"), MurimCoreMath::Lerp(10.0, 20.0, 0.25), 12.5);
	TestEqual(TEXT("Lerp alpha 0.5"), MurimCoreMath::Lerp(10.0, 20.0, 0.5), 15.0);
	TestEqual(TEXT("Lerp alpha 1"), MurimCoreMath::Lerp(10.0, 20.0, 1.0), 20.0);
	TestEqual(TEXT("Lerp reversed A>B"), MurimCoreMath::Lerp(20.0, 10.0, 0.25), 17.5);
	TestEqual(TEXT("Lerp negative extrapolation"), MurimCoreMath::Lerp(10.0, 20.0, -0.5), 5.0);
	TestEqual(TEXT("Lerp positive extrapolation"), MurimCoreMath::Lerp(10.0, 20.0, 1.5), 25.0);
	TestFalse(TEXT("Lerp NaN alpha is non-finite"),
	          MurimCoreMath::IsFiniteDouble(MurimCoreMath::Lerp(1.0, 2.0, QuietNaN)));

	// 3. Smoothstep01: exact cubic values, monotonicity, out-of-range clamp, non-finite.
	const double Smooth25 = MurimCoreMath::Smoothstep01(0.25);
	const double Smooth50 = MurimCoreMath::Smoothstep01(0.5);
	const double Smooth75 = MurimCoreMath::Smoothstep01(0.75);
	TestEqual(TEXT("Smoothstep01(0)"), MurimCoreMath::Smoothstep01(0.0), 0.0);
	TestEqual(TEXT("Smoothstep01(1)"), MurimCoreMath::Smoothstep01(1.0), 1.0);
	TestEqual(TEXT("Smoothstep01(0.5)"), Smooth50, 0.5);
	TestEqual(TEXT("Smoothstep01(0.25) == 5/32"), Smooth25, 0.15625, 1e-12);
	TestEqual(TEXT("Smoothstep01(0.75) == 27/32"), Smooth75, 0.84375, 1e-12);
	TestTrue(TEXT("Smoothstep01 strictly monotonic"),
	         0.0 < Smooth25 && Smooth25 < Smooth50 && Smooth50 < Smooth75 && Smooth75 < 1.0);
	TestEqual(TEXT("Smoothstep01(-0.5) clamps to 0"), MurimCoreMath::Smoothstep01(-0.5), 0.0);
	TestEqual(TEXT("Smoothstep01(1.5) clamps to 1"), MurimCoreMath::Smoothstep01(1.5), 1.0);
	TestEqual(TEXT("Smoothstep01(NaN) == 0"), MurimCoreMath::Smoothstep01(QuietNaN), 0.0);
	TestEqual(TEXT("Smoothstep01(+Inf) == 1"), MurimCoreMath::Smoothstep01(PosInf), 1.0);
	TestEqual(TEXT("Smoothstep01(-Inf) == 0"), MurimCoreMath::Smoothstep01(NegInf), 0.0);

	// 4. Smootherstep01: exact quintic values, comparison with Smoothstep01, out-of-range, non-finite.
	const double Smoother25 = MurimCoreMath::Smootherstep01(0.25);
	const double Smoother50 = MurimCoreMath::Smootherstep01(0.5);
	const double Smoother75 = MurimCoreMath::Smootherstep01(0.75);
	TestEqual(TEXT("Smootherstep01(0)"), MurimCoreMath::Smootherstep01(0.0), 0.0);
	TestEqual(TEXT("Smootherstep01(1)"), MurimCoreMath::Smootherstep01(1.0), 1.0);
	TestEqual(TEXT("Smootherstep01(0.5)"), Smoother50, 0.5);
	TestEqual(TEXT("Smootherstep01(0.25) == 53/512"), Smoother25, 0.103515625, 1e-12);
	TestEqual(TEXT("Smootherstep01(0.75) == 459/512"), Smoother75, 0.896484375, 1e-12);
	TestTrue(TEXT("Smootherstep01 flatter at 0.25 than Smoothstep01"), Smoother25 < Smooth25);
	TestTrue(TEXT("Smootherstep01 steeper toward 1 at 0.75 than Smoothstep01"), Smoother75 > Smooth75);
	TestEqual(TEXT("Smootherstep01(-1.0) clamps to 0"), MurimCoreMath::Smootherstep01(-1.0), 0.0);
	TestEqual(TEXT("Smootherstep01(2.0) clamps to 1"), MurimCoreMath::Smootherstep01(2.0), 1.0);
	TestEqual(TEXT("Smootherstep01(NaN) == 0"), MurimCoreMath::Smootherstep01(QuietNaN), 0.0);
	TestEqual(TEXT("Smootherstep01(+Inf) == 1"), MurimCoreMath::Smootherstep01(PosInf), 1.0);
	TestEqual(TEXT("Smootherstep01(-Inf) == 0"), MurimCoreMath::Smootherstep01(NegInf), 0.0);

	// 5. RationalDampAlpha: dt/(dt+tau), dt<=0, tau<=0, huge dt.
	TestEqual(TEXT("RationalDampAlpha dt==tau -> 0.5"), MurimCoreMath::RationalDampAlpha(0.05, 0.05), 0.5, 1e-12);
	TestEqual(TEXT("RationalDampAlpha 0.1/(0.1+0.3) -> 0.25"), MurimCoreMath::RationalDampAlpha(0.1, 0.3), 0.25, 1e-12);
	TestEqual(TEXT("RationalDampAlpha 0.3/(0.3+0.1) -> 0.75"), MurimCoreMath::RationalDampAlpha(0.3, 0.1), 0.75, 1e-12);
	TestEqual(TEXT("RationalDampAlpha dt==0 -> 0"), MurimCoreMath::RationalDampAlpha(0.0, 0.05), 0.0);
	TestEqual(TEXT("RationalDampAlpha dt==0, tau==0 -> 0"), MurimCoreMath::RationalDampAlpha(0.0, 0.0), 0.0);
	TestEqual(TEXT("RationalDampAlpha dt<0 -> 0"), MurimCoreMath::RationalDampAlpha(-0.1, 0.05), 0.0);
	TestEqual(TEXT("RationalDampAlpha tau==0 -> 1"), MurimCoreMath::RationalDampAlpha(0.05, 0.0), 1.0);
	TestEqual(TEXT("RationalDampAlpha tau<0 -> 1"), MurimCoreMath::RationalDampAlpha(0.05, -0.5), 1.0);
	const double HugeDamp = MurimCoreMath::RationalDampAlpha(1e9, 1.0);
	TestTrue(TEXT("RationalDampAlpha huge dt approaches 1"), HugeDamp > 0.99999999 && HugeDamp <= 1.0);

	// 6. MoveTowards: positive clamp, negative clamp, exact/overshoot snap, MaxDelta<=0, Current==Target.
	TestEqual(TEXT("MoveTowards positive step"), MurimCoreMath::MoveTowards(1.0, 10.0, 2.5), 3.5);
	TestEqual(TEXT("MoveTowards negative step"), MurimCoreMath::MoveTowards(10.0, 1.0, 2.5), 7.5);
	TestEqual(TEXT("MoveTowards positive snap"), MurimCoreMath::MoveTowards(8.0, 10.0, 3.0), 10.0);
	TestEqual(TEXT("MoveTowards negative snap"), MurimCoreMath::MoveTowards(10.0, 8.0, 3.0), 8.0);
	TestEqual(TEXT("MoveTowards exact positive boundary"), MurimCoreMath::MoveTowards(7.0, 10.0, 3.0), 10.0);
	TestEqual(TEXT("MoveTowards exact negative boundary"), MurimCoreMath::MoveTowards(10.0, 7.0, 3.0), 7.0);
	TestEqual(TEXT("MoveTowards MaxDelta==0 stays"), MurimCoreMath::MoveTowards(1.0, 10.0, 0.0), 1.0);
	TestEqual(TEXT("MoveTowards MaxDelta<0 stays"), MurimCoreMath::MoveTowards(1.0, 10.0, -5.0), 1.0);
	TestEqual(TEXT("MoveTowards Current==Target"), MurimCoreMath::MoveTowards(4.0, 4.0, 1.0), 4.0);

	// 7. IsFiniteDouble: finite extremes vs NaN/+Inf/-Inf.
	TestTrue(TEXT("IsFiniteDouble 0.0"), MurimCoreMath::IsFiniteDouble(0.0));
	TestTrue(TEXT("IsFiniteDouble -0.0"), MurimCoreMath::IsFiniteDouble(-0.0));
	TestTrue(TEXT("IsFiniteDouble DBL_MAX"), MurimCoreMath::IsFiniteDouble(std::numeric_limits<double>::max()));
	TestTrue(TEXT("IsFiniteDouble -DBL_MAX"), MurimCoreMath::IsFiniteDouble(-std::numeric_limits<double>::max()));
	TestTrue(TEXT("IsFiniteDouble DBL_MIN"), MurimCoreMath::IsFiniteDouble(std::numeric_limits<double>::min()));
	TestFalse(TEXT("IsFiniteDouble NaN"), MurimCoreMath::IsFiniteDouble(QuietNaN));
	TestFalse(TEXT("IsFiniteDouble +Inf"), MurimCoreMath::IsFiniteDouble(PosInf));
	TestFalse(TEXT("IsFiniteDouble -Inf"), MurimCoreMath::IsFiniteDouble(NegInf));

	// 8. IsFiniteColor: finite colors + each channel R/G/B/A individually NaN/+Inf/-Inf.
	TestTrue(TEXT("IsFiniteColor unit"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.5f, 0.25f, 1.0f, 1.0f}));
	TestTrue(TEXT("IsFiniteColor signed"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{-10.0f, 0.0f, 100.0f, 0.0f}));
	TestFalse(TEXT("IsFiniteColor R NaN"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{QuietNaNF, 0.0f, 0.0f, 1.0f}));
	TestFalse(TEXT("IsFiniteColor R +Inf"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{PosInfF, 0.0f, 0.0f, 1.0f}));
	TestFalse(TEXT("IsFiniteColor R -Inf"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{NegInfF, 0.0f, 0.0f, 1.0f}));
	TestFalse(TEXT("IsFiniteColor G NaN"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.0f, QuietNaNF, 0.0f, 1.0f}));
	TestFalse(TEXT("IsFiniteColor G +Inf"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.0f, PosInfF, 0.0f, 1.0f}));
	TestFalse(TEXT("IsFiniteColor G -Inf"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.0f, NegInfF, 0.0f, 1.0f}));
	TestFalse(TEXT("IsFiniteColor B NaN"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.0f, 0.0f, QuietNaNF, 1.0f}));
	TestFalse(TEXT("IsFiniteColor B +Inf"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.0f, 0.0f, PosInfF, 1.0f}));
	TestFalse(TEXT("IsFiniteColor B -Inf"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.0f, 0.0f, NegInfF, 1.0f}));
	TestFalse(TEXT("IsFiniteColor A NaN"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.0f, 0.0f, 0.0f, QuietNaNF}));
	TestFalse(TEXT("IsFiniteColor A +Inf"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.0f, 0.0f, 0.0f, PosInfF}));
	TestFalse(TEXT("IsFiniteColor A -Inf"), MurimCoreMath::IsFiniteColor(FMurimLinearColor{0.0f, 0.0f, 0.0f, NegInfF}));

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreMathTrigTest, "MurimCore.Math.AnglesLutTrigAndAtan2Octants",
                                 MurimCoreMathTests::GMathTestFlags)

bool FMurimCoreMathTrigTest::RunTest(const FString& Parameters)
{
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();
	const double PosInf = std::numeric_limits<double>::infinity();
	const double NegInf = -std::numeric_limits<double>::infinity();

	// 1. WrapAngle360: identity, multiples, negative, tiny negative rounding to 360->0, non-finite.
	TestEqual(TEXT("WrapAngle360(0)"), MurimCoreMath::WrapAngle360(0.0), 0.0);
	TestEqual(TEXT("WrapAngle360(45)"), MurimCoreMath::WrapAngle360(45.0), 45.0);
	TestEqual(TEXT("WrapAngle360(359.5)"), MurimCoreMath::WrapAngle360(359.5), 359.5);
	TestEqual(TEXT("WrapAngle360(360)"), MurimCoreMath::WrapAngle360(360.0), 0.0);
	TestEqual(TEXT("WrapAngle360(-360)"), MurimCoreMath::WrapAngle360(-360.0), 0.0);
	TestEqual(TEXT("WrapAngle360(-1)"), MurimCoreMath::WrapAngle360(-1.0), 359.0);
	TestEqual(TEXT("WrapAngle360(725)"), MurimCoreMath::WrapAngle360(725.0), 5.0);
	TestEqual(TEXT("WrapAngle360(-725)"), MurimCoreMath::WrapAngle360(-725.0), 355.0);
	TestEqual(TEXT("WrapAngle360(-1e-18) clamps 360 to 0"), MurimCoreMath::WrapAngle360(-1e-18), 0.0);
	TestEqual(TEXT("WrapAngle360(NaN)"), MurimCoreMath::WrapAngle360(QuietNaN), 0.0);
	TestEqual(TEXT("WrapAngle360(+Inf)"), MurimCoreMath::WrapAngle360(PosInf), 0.0);
	TestEqual(TEXT("WrapAngle360(-Inf)"), MurimCoreMath::WrapAngle360(NegInf), 0.0);

	// 2. ShortestAngleDeltaDeg: direct, wrap-positive, wrap-negative, exact +-180, multi-turn, NaN.
	TestEqual(TEXT("ShortestAngleDeltaDeg 10->40"), MurimCoreMath::ShortestAngleDeltaDeg(10.0, 40.0), 30.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg 40->10"), MurimCoreMath::ShortestAngleDeltaDeg(40.0, 10.0), -30.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg 350->10 wraps +20"), MurimCoreMath::ShortestAngleDeltaDeg(350.0, 10.0), 20.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg 10->350 wraps -20"), MurimCoreMath::ShortestAngleDeltaDeg(10.0, 350.0),
	          -20.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg exact +180"), MurimCoreMath::ShortestAngleDeltaDeg(0.0, 180.0), 180.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg exact -180"), MurimCoreMath::ShortestAngleDeltaDeg(180.0, 0.0), -180.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg 0->181 wraps -179"), MurimCoreMath::ShortestAngleDeltaDeg(0.0, 181.0),
	          -179.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg 181->0 wraps +179"), MurimCoreMath::ShortestAngleDeltaDeg(181.0, 0.0), 179.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg multi-turn"), MurimCoreMath::ShortestAngleDeltaDeg(720.0, -350.0), 10.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg same angle"), MurimCoreMath::ShortestAngleDeltaDeg(90.0, 90.0), 0.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg NaN->10"), MurimCoreMath::ShortestAngleDeltaDeg(QuietNaN, 10.0), 10.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg 10->NaN"), MurimCoreMath::ShortestAngleDeltaDeg(10.0, QuietNaN), -10.0);
	TestEqual(TEXT("ShortestAngleDeltaDeg NaN->NaN"), MurimCoreMath::ShortestAngleDeltaDeg(QuietNaN, QuietNaN), 0.0);

	// 3. LutSinNormalized: exact entries, fractional interp, 255->0 wrap, negative/multi-turn, -1e-18, non-finite.
	TestEqual(TEXT("LutSinNormalized(0.0)"), MurimCoreMath::LutSinNormalized(0.0), 0.0, 1e-12);
	TestEqual(TEXT("LutSinNormalized(0.25)"), MurimCoreMath::LutSinNormalized(0.25), 1.0, 1e-12);
	TestEqual(TEXT("LutSinNormalized(0.5)"), MurimCoreMath::LutSinNormalized(0.5), 0.0, 1e-12);
	TestEqual(TEXT("LutSinNormalized(0.75)"), MurimCoreMath::LutSinNormalized(0.75), -1.0, 1e-12);
	TestEqual(TEXT("LutSinNormalized(1.0)"), MurimCoreMath::LutSinNormalized(1.0), 0.0, 1e-12);
	TestEqual(TEXT("LutSinNormalized(0.125) == sqrt(2)/2"), MurimCoreMath::LutSinNormalized(0.125), 0.7071067811865475,
	          1e-12);
	TestEqual(TEXT("LutSinNormalized fractional interp 0->1"), MurimCoreMath::LutSinNormalized(0.5 / 256.0),
	          0.01227061426145615, 1e-12);
	TestEqual(TEXT("LutSinNormalized wrap interp 255->0"), MurimCoreMath::LutSinNormalized(255.5 / 256.0),
	          -0.0122706142614562, 1e-12);
	TestEqual(TEXT("LutSinNormalized(-0.25)"), MurimCoreMath::LutSinNormalized(-0.25), -1.0, 1e-12);
	TestEqual(TEXT("LutSinNormalized(2.25)"), MurimCoreMath::LutSinNormalized(2.25), 1.0, 1e-12);
	TestEqual(TEXT("LutSinNormalized(-1e-18) clamps to 0"), MurimCoreMath::LutSinNormalized(-1e-18), 0.0, 1e-12);
	TestEqual(TEXT("LutSinNormalized(NaN)"), MurimCoreMath::LutSinNormalized(QuietNaN), 0.0);
	TestEqual(TEXT("LutSinNormalized(+Inf)"), MurimCoreMath::LutSinNormalized(PosInf), 0.0);
	TestEqual(TEXT("LutSinNormalized(-Inf)"), MurimCoreMath::LutSinNormalized(NegInf), 0.0);

	// 4. LutCosNormalized: exact entries, negative wrap, non-finite.
	TestEqual(TEXT("LutCosNormalized(0.0)"), MurimCoreMath::LutCosNormalized(0.0), 1.0, 1e-12);
	TestEqual(TEXT("LutCosNormalized(0.25)"), MurimCoreMath::LutCosNormalized(0.25), 0.0, 1e-12);
	TestEqual(TEXT("LutCosNormalized(0.5)"), MurimCoreMath::LutCosNormalized(0.5), -1.0, 1e-12);
	TestEqual(TEXT("LutCosNormalized(0.75)"), MurimCoreMath::LutCosNormalized(0.75), 0.0, 1e-12);
	TestEqual(TEXT("LutCosNormalized(-0.5)"), MurimCoreMath::LutCosNormalized(-0.5), -1.0, 1e-12);
	TestEqual(TEXT("LutCosNormalized(NaN)"), MurimCoreMath::LutCosNormalized(QuietNaN), 0.0);
	TestEqual(TEXT("LutCosNormalized(+Inf)"), MurimCoreMath::LutCosNormalized(PosInf), 0.0);

	// 5. LutSinDeg & LutCosDeg: cardinals, non-grid angles, wraps, non-finite.
	TestEqual(TEXT("LutSinDeg(0)"), MurimCoreMath::LutSinDeg(0.0), 0.0, 1e-12);
	TestEqual(TEXT("LutSinDeg(90)"), MurimCoreMath::LutSinDeg(90.0), 1.0, 1e-12);
	TestEqual(TEXT("LutSinDeg(180)"), MurimCoreMath::LutSinDeg(180.0), 0.0, 1e-12);
	TestEqual(TEXT("LutSinDeg(270)"), MurimCoreMath::LutSinDeg(270.0), -1.0, 1e-12);
	TestEqual(TEXT("LutSinDeg(360)"), MurimCoreMath::LutSinDeg(360.0), 0.0, 1e-12);
	TestEqual(TEXT("LutSinDeg(-90)"), MurimCoreMath::LutSinDeg(-90.0), -1.0, 1e-12);
	TestEqual(TEXT("LutSinDeg(30) non-grid"), MurimCoreMath::LutSinDeg(30.0), 0.5, 2e-4);
	TestEqual(TEXT("LutSinDeg(NaN)"), MurimCoreMath::LutSinDeg(QuietNaN), 0.0);
	TestEqual(TEXT("LutSinDeg(+Inf)"), MurimCoreMath::LutSinDeg(PosInf), 0.0);

	TestEqual(TEXT("LutCosDeg(0)"), MurimCoreMath::LutCosDeg(0.0), 1.0, 1e-12);
	TestEqual(TEXT("LutCosDeg(90)"), MurimCoreMath::LutCosDeg(90.0), 0.0, 1e-12);
	TestEqual(TEXT("LutCosDeg(180)"), MurimCoreMath::LutCosDeg(180.0), -1.0, 1e-12);
	TestEqual(TEXT("LutCosDeg(270)"), MurimCoreMath::LutCosDeg(270.0), 0.0, 1e-12);
	TestEqual(TEXT("LutCosDeg(360)"), MurimCoreMath::LutCosDeg(360.0), 1.0, 1e-12);
	TestEqual(TEXT("LutCosDeg(-90)"), MurimCoreMath::LutCosDeg(-90.0), 0.0, 1e-12);
	TestEqual(TEXT("LutCosDeg(60) non-grid"), MurimCoreMath::LutCosDeg(60.0), 0.5, 2e-4);
	TestEqual(TEXT("LutCosDeg(NaN)"), MurimCoreMath::LutCosDeg(QuietNaN), 0.0);
	TestEqual(TEXT("LutCosDeg(-Inf)"), MurimCoreMath::LutCosDeg(NegInf), 0.0);

	// 6. Atan2Deg: guards, cardinals, Tan15 split, and all 8 octants (|X|>=|Y| vs <, U<=Tan15 vs >Tan15).
	TestEqual(TEXT("Atan2Deg(0, 0)"), MurimCoreMath::Atan2Deg(0.0, 0.0), 0.0);
	TestEqual(TEXT("Atan2Deg(NaN, 1)"), MurimCoreMath::Atan2Deg(QuietNaN, 1.0), 0.0);
	TestEqual(TEXT("Atan2Deg(1, NaN)"), MurimCoreMath::Atan2Deg(1.0, QuietNaN), 0.0);
	TestEqual(TEXT("Atan2Deg(+Inf, 1)"), MurimCoreMath::Atan2Deg(PosInf, 1.0), 0.0);
	TestEqual(TEXT("Atan2Deg(1, -Inf)"), MurimCoreMath::Atan2Deg(1.0, NegInf), 0.0);

	TestEqual(TEXT("Atan2Deg +X"), MurimCoreMath::Atan2Deg(0.0, 1.0), 0.0, 1e-6);
	TestEqual(TEXT("Atan2Deg +Y"), MurimCoreMath::Atan2Deg(1.0, 0.0), 90.0, 1e-6);
	TestEqual(TEXT("Atan2Deg -X"), MurimCoreMath::Atan2Deg(0.0, -1.0), 180.0, 1e-6);
	TestEqual(TEXT("Atan2Deg -Y"), MurimCoreMath::Atan2Deg(-1.0, 0.0), -90.0, 1e-6);

	// Tight polynomial accuracy checks around U <= Tan15 and U > Tan15 split.
	TestEqual(TEXT("Atan2Deg(0.1, 1.0) U<=Tan15"), MurimCoreMath::Atan2Deg(0.1, 1.0), 5.7105931375, 1e-6);
	TestEqual(TEXT("Atan2Deg(0.25, 1.0) kills poly coeff mutants"), MurimCoreMath::Atan2Deg(0.25, 1.0), 14.0362434679,
	          5e-6);
	TestEqual(TEXT("Atan2Deg(0.267, 1.0) just below Tan15"), MurimCoreMath::Atan2Deg(0.267, 1.0), 14.9492463347, 1e-5);
	TestEqual(TEXT("Atan2Deg(0.269, 1.0) just above Tan15"), MurimCoreMath::Atan2Deg(0.269, 1.0), 15.0561589743, 1e-5);

	// All 8 octants: Q1 (octants 1 & 2), Q2 (3 & 4), Q3 (5 & 6), Q4 (7 & 8).
	TestEqual(TEXT("Atan2Deg Q1 octant 1 (0.5, 1.0)"), MurimCoreMath::Atan2Deg(0.5, 1.0), 26.5650511771, 1e-5);
	TestEqual(TEXT("Atan2Deg Q1 diagonal (1.0, 1.0)"), MurimCoreMath::Atan2Deg(1.0, 1.0), 45.0, 1e-5);
	TestEqual(TEXT("Atan2Deg Q1 octant 2 (1.0, 0.5)"), MurimCoreMath::Atan2Deg(1.0, 0.5), 63.4349488229, 1e-5);
	TestEqual(TEXT("Atan2Deg Q1 octant 2 (1.0, 0.1)"), MurimCoreMath::Atan2Deg(1.0, 0.1), 84.2894068625, 1e-5);
	TestEqual(TEXT("Atan2Deg Q2 octant 3 (1.0, -0.5)"), MurimCoreMath::Atan2Deg(1.0, -0.5), 116.5650511771, 1e-5);
	TestEqual(TEXT("Atan2Deg Q2 diagonal (1.0, -1.0)"), MurimCoreMath::Atan2Deg(1.0, -1.0), 135.0, 1e-5);
	TestEqual(TEXT("Atan2Deg Q2 octant 4 (0.5, -1.0)"), MurimCoreMath::Atan2Deg(0.5, -1.0), 153.4349488229, 1e-5);
	TestEqual(TEXT("Atan2Deg Q3 octant 5 (-0.5, -1.0)"), MurimCoreMath::Atan2Deg(-0.5, -1.0), -153.4349488229, 1e-5);
	TestEqual(TEXT("Atan2Deg Q3 diagonal (-1.0, -1.0)"), MurimCoreMath::Atan2Deg(-1.0, -1.0), -135.0, 1e-5);
	TestEqual(TEXT("Atan2Deg Q3 octant 6 (-1.0, -0.5)"), MurimCoreMath::Atan2Deg(-1.0, -0.5), -116.5650511771, 1e-5);
	TestEqual(TEXT("Atan2Deg Q4 octant 7 (-1.0, 0.5)"), MurimCoreMath::Atan2Deg(-1.0, 0.5), -63.4349488229, 1e-5);
	TestEqual(TEXT("Atan2Deg Q4 diagonal (-1.0, 1.0)"), MurimCoreMath::Atan2Deg(-1.0, 1.0), -45.0, 1e-5);
	TestEqual(TEXT("Atan2Deg Q4 octant 8 (-0.5, 1.0)"), MurimCoreMath::Atan2Deg(-0.5, 1.0), -26.5650511771, 1e-5);

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCoreMathVectorTest, "MurimCore.Math.NormalizeAndDirectionToYawPitch",
                                 MurimCoreMathTests::GMathTestFlags)

bool FMurimCoreMathVectorTest::RunTest(const FString& Parameters)
{
	const double QuietNaN = std::numeric_limits<double>::quiet_NaN();
	const double PosInf = std::numeric_limits<double>::infinity();

	// 1. Normalize2D: standard, negative, large, threshold 1e-12, custom fallbacks, NaN/Inf/overflow.
	const FMurimVec2 N2Pos = MurimCoreMath::Normalize2D(3.0, 4.0);
	TestEqual(TEXT("Normalize2D(3,4).X"), N2Pos.X, 0.6, 1e-12);
	TestEqual(TEXT("Normalize2D(3,4).Y"), N2Pos.Y, 0.8, 1e-12);

	const FMurimVec2 N2Neg = MurimCoreMath::Normalize2D(-3.0, -4.0);
	TestEqual(TEXT("Normalize2D(-3,-4).X"), N2Neg.X, -0.6, 1e-12);
	TestEqual(TEXT("Normalize2D(-3,-4).Y"), N2Neg.Y, -0.8, 1e-12);

	const FMurimVec2 N2Large = MurimCoreMath::Normalize2D(3e6, 4e6);
	TestEqual(TEXT("Normalize2D(3e6,4e6).X"), N2Large.X, 0.6, 1e-12);
	TestEqual(TEXT("Normalize2D(3e6,4e6).Y"), N2Large.Y, 0.8, 1e-12);

	const FMurimVec2 N2ZeroDef = MurimCoreMath::Normalize2D(0.0, 0.0);
	TestEqual(TEXT("Normalize2D(0,0) default fallback X"), N2ZeroDef.X, 1.0);
	TestEqual(TEXT("Normalize2D(0,0) default fallback Y"), N2ZeroDef.Y, 0.0);

	const FMurimVec2 N2ZeroCustom = MurimCoreMath::Normalize2D(0.0, 0.0, -0.6, 0.8);
	TestEqual(TEXT("Normalize2D(0,0) custom fallback X"), N2ZeroCustom.X, -0.6);
	TestEqual(TEXT("Normalize2D(0,0) custom fallback Y"), N2ZeroCustom.Y, 0.8);

	const FMurimVec2 N2AtThreshold = MurimCoreMath::Normalize2D(1e-6, 0.0, 0.0, 1.0);
	TestEqual(TEXT("Normalize2D at LenSq<=1e-12 uses fallback X"), N2AtThreshold.X, 0.0);
	TestEqual(TEXT("Normalize2D at LenSq<=1e-12 uses fallback Y"), N2AtThreshold.Y, 1.0);

	const FMurimVec2 N2AboveThreshold = MurimCoreMath::Normalize2D(1.0001e-6, 0.0, 0.0, 1.0);
	TestEqual(TEXT("Normalize2D above LenSq>1e-12 normalizes X"), N2AboveThreshold.X, 1.0, 1e-12);
	TestEqual(TEXT("Normalize2D above LenSq>1e-12 normalizes Y"), N2AboveThreshold.Y, 0.0, 1e-12);

	const FMurimVec2 N2NanX = MurimCoreMath::Normalize2D(QuietNaN, 1.0, 0.0, 1.0);
	TestEqual(TEXT("Normalize2D NaN X fallback X"), N2NanX.X, 0.0);
	TestEqual(TEXT("Normalize2D NaN X fallback Y"), N2NanX.Y, 1.0);

	const FMurimVec2 N2NanY = MurimCoreMath::Normalize2D(1.0, QuietNaN, -1.0, 0.0);
	TestEqual(TEXT("Normalize2D NaN Y fallback X"), N2NanY.X, -1.0);
	TestEqual(TEXT("Normalize2D NaN Y fallback Y"), N2NanY.Y, 0.0);

	const FMurimVec2 N2Inf = MurimCoreMath::Normalize2D(PosInf, 1.0, 0.0, -1.0);
	TestEqual(TEXT("Normalize2D +Inf fallback X"), N2Inf.X, 0.0);
	TestEqual(TEXT("Normalize2D +Inf fallback Y"), N2Inf.Y, -1.0);

	const FMurimVec2 N2Overflow = MurimCoreMath::Normalize2D(1e200, 1e200, 0.0, 1.0);
	TestEqual(TEXT("Normalize2D squared overflow fallback X"), N2Overflow.X, 0.0);
	TestEqual(TEXT("Normalize2D squared overflow fallback Y"), N2Overflow.Y, 1.0);

	// 2. Normalize3D: standard, negative, large, threshold 1e-12, custom FallbackZ, NaN/Inf/overflow.
	const FMurimVec3 N3Pos = MurimCoreMath::Normalize3D(2.0, 3.0, 6.0);
	TestEqual(TEXT("Normalize3D(2,3,6).X"), N3Pos.X, 2.0 / 7.0, 1e-12);
	TestEqual(TEXT("Normalize3D(2,3,6).Y"), N3Pos.Y, 3.0 / 7.0, 1e-12);
	TestEqual(TEXT("Normalize3D(2,3,6).Z"), N3Pos.Z, 6.0 / 7.0, 1e-12);

	const FMurimVec3 N3Neg = MurimCoreMath::Normalize3D(-2.0, -3.0, -6.0);
	TestEqual(TEXT("Normalize3D(-2,-3,-6).X"), N3Neg.X, -2.0 / 7.0, 1e-12);
	TestEqual(TEXT("Normalize3D(-2,-3,-6).Y"), N3Neg.Y, -3.0 / 7.0, 1e-12);
	TestEqual(TEXT("Normalize3D(-2,-3,-6).Z"), N3Neg.Z, -6.0 / 7.0, 1e-12);

	const FMurimVec3 N3ZeroDef = MurimCoreMath::Normalize3D(0.0, 0.0, 0.0);
	TestEqual(TEXT("Normalize3D(0,0,0) default fallback X"), N3ZeroDef.X, 0.0);
	TestEqual(TEXT("Normalize3D(0,0,0) default fallback Y"), N3ZeroDef.Y, 0.0);
	TestEqual(TEXT("Normalize3D(0,0,0) default fallback Z"), N3ZeroDef.Z, 1.0);

	const FMurimVec3 N3ZeroCustom = MurimCoreMath::Normalize3D(0.0, 0.0, 0.0, -1.0);
	TestEqual(TEXT("Normalize3D(0,0,0) custom fallback Z"), N3ZeroCustom.Z, -1.0);

	const FMurimVec3 N3AtThreshold = MurimCoreMath::Normalize3D(0.0, 1e-6, 0.0, -1.0);
	TestEqual(TEXT("Normalize3D at LenSq<=1e-12 uses fallback Y"), N3AtThreshold.Y, 0.0);
	TestEqual(TEXT("Normalize3D at LenSq<=1e-12 uses fallback Z"), N3AtThreshold.Z, -1.0);

	const FMurimVec3 N3AboveThreshold = MurimCoreMath::Normalize3D(0.0, 1.0001e-6, 0.0, -1.0);
	TestEqual(TEXT("Normalize3D above LenSq>1e-12 normalizes Y"), N3AboveThreshold.Y, 1.0, 1e-12);
	TestEqual(TEXT("Normalize3D above LenSq>1e-12 normalizes Z"), N3AboveThreshold.Z, 0.0, 1e-12);

	const FMurimVec3 N3NanX = MurimCoreMath::Normalize3D(QuietNaN, 1.0, 0.0, -1.0);
	const FMurimVec3 N3NanY = MurimCoreMath::Normalize3D(1.0, QuietNaN, 0.0, -1.0);
	const FMurimVec3 N3NanZ = MurimCoreMath::Normalize3D(0.0, 1.0, QuietNaN, -1.0);
	const FMurimVec3 N3Inf = MurimCoreMath::Normalize3D(PosInf, 0.0, 0.0, -1.0);
	const FMurimVec3 N3Overflow = MurimCoreMath::Normalize3D(1e200, 1e200, 1e200, -1.0);
	TestEqual(TEXT("Normalize3D NaN X fallback Z"), N3NanX.Z, -1.0);
	TestEqual(TEXT("Normalize3D NaN Y fallback Z"), N3NanY.Z, -1.0);
	TestEqual(TEXT("Normalize3D NaN Z fallback Z"), N3NanZ.Z, -1.0);
	TestEqual(TEXT("Normalize3D +Inf fallback Z"), N3Inf.Z, -1.0);
	TestEqual(TEXT("Normalize3D overflow fallback Z"), N3Overflow.Z, -1.0);

	// 3. DirectionToYawPitchDeg: all 6 cardinals, non-unit diagonals, zero vector, and NaN/Inf fallback.
	double Yaw = -999.0;
	double Pitch = -999.0;

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{1.0, 0.0, 0.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir +X yaw"), Yaw, 0.0, 1e-5);
	TestEqual(TEXT("Dir +X pitch"), Pitch, 0.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{0.0, 1.0, 0.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir +Y yaw"), Yaw, 90.0, 1e-5);
	TestEqual(TEXT("Dir +Y pitch"), Pitch, 0.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{-1.0, 0.0, 0.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir -X yaw"), Yaw, 180.0, 1e-5);
	TestEqual(TEXT("Dir -X pitch"), Pitch, 0.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{0.0, -1.0, 0.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir -Y yaw wrapped to 270"), Yaw, 270.0, 1e-5);
	TestEqual(TEXT("Dir -Y pitch"), Pitch, 0.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{0.0, 0.0, 1.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir +Z yaw"), Yaw, 0.0, 1e-5);
	TestEqual(TEXT("Dir +Z pitch"), Pitch, 90.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{0.0, 0.0, -1.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir -Z yaw"), Yaw, 0.0, 1e-5);
	TestEqual(TEXT("Dir -Z pitch"), Pitch, -90.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{3.0, 4.0, 5.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir (3,4,5) yaw"), Yaw, 53.1301023542, 1e-5);
	TestEqual(TEXT("Dir (3,4,5) pitch"), Pitch, 45.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{-1.0, -1.0, -1.4142135623730951}, Yaw, Pitch);
	TestEqual(TEXT("Dir negative diagonal yaw"), Yaw, 225.0, 1e-5);
	TestEqual(TEXT("Dir negative diagonal pitch"), Pitch, -45.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{0.0, 0.0, 0.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir zero fallback yaw"), Yaw, 0.0, 1e-5);
	TestEqual(TEXT("Dir zero fallback pitch == +90"), Pitch, 90.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{QuietNaN, 1.0, 0.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir NaN fallback yaw"), Yaw, 0.0, 1e-5);
	TestEqual(TEXT("Dir NaN fallback pitch == +90"), Pitch, 90.0, 1e-5);

	MurimCoreMath::DirectionToYawPitchDeg(FMurimVec3{PosInf, 0.0, 0.0}, Yaw, Pitch);
	TestEqual(TEXT("Dir +Inf fallback yaw"), Yaw, 0.0, 1e-5);
	TestEqual(TEXT("Dir +Inf fallback pitch == +90"), Pitch, 90.0, 1e-5);

	return !HasAnyErrors();
}

#endif
