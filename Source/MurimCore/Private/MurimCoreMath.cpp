#include "MurimCoreMath.h"
#include "Math/UnrealMathUtility.h"

namespace
{
constexpr int32 GLutSize = 256;
constexpr double GSineLut256[GLutSize] = {
    0.0000000000000000,  0.0245412285229123,  0.0490676743274180,  0.0735645635996674,  0.0980171403295606,
    0.1224106751992162,  0.1467304744553617,  0.1709618887603012,  0.1950903220161282,  0.2191012401568698,
    0.2429801799032639,  0.2667127574748984,  0.2902846772544623,  0.3136817403988915,  0.3368898533922201,
    0.3598950365349881,  0.3826834323650898,  0.4052413140049899,  0.4275550934302821,  0.4496113296546065,
    0.4713967368259976,  0.4928981922297840,  0.5141027441932217,  0.5349976198870972,  0.5555702330196022,
    0.5758081914178453,  0.5956993044924334,  0.6152315905806268,  0.6343932841636455,  0.6531728429537768,
    0.6715589548470183,  0.6895405447370668,  0.7071067811865475,  0.7242470829514669,  0.7409511253549591,
    0.7572088465064845,  0.7730104533627370,  0.7883464276266062,  0.8032075314806448,  0.8175848131515837,
    0.8314696123025452,  0.8448535652497070,  0.8577286100002721,  0.8700869911087113,  0.8819212643483549,
    0.8932243011955153,  0.9039892931234433,  0.9142097557035307,  0.9238795325112867,  0.9329927988347388,
    0.9415440651830208,  0.9495281805930367,  0.9569403357322089,  0.9637760657954398,  0.9700312531945440,
    0.9757021300385286,  0.9807852804032304,  0.9852776423889412,  0.9891765099647810,  0.9924795345987100,
    0.9951847266721968,  0.9972904566786902,  0.9987954562051724,  0.9996988186962042,  1.0000000000000000,
    0.9996988186962042,  0.9987954562051724,  0.9972904566786902,  0.9951847266721969,  0.9924795345987100,
    0.9891765099647810,  0.9852776423889412,  0.9807852804032304,  0.9757021300385286,  0.9700312531945440,
    0.9637760657954398,  0.9569403357322089,  0.9495281805930367,  0.9415440651830208,  0.9329927988347388,
    0.9238795325112867,  0.9142097557035307,  0.9039892931234434,  0.8932243011955152,  0.8819212643483550,
    0.8700869911087115,  0.8577286100002721,  0.8448535652497072,  0.8314696123025455,  0.8175848131515837,
    0.8032075314806449,  0.7883464276266063,  0.7730104533627371,  0.7572088465064847,  0.7409511253549590,
    0.7242470829514669,  0.7071067811865476,  0.6895405447370671,  0.6715589548470186,  0.6531728429537766,
    0.6343932841636455,  0.6152315905806269,  0.5956993044924335,  0.5758081914178454,  0.5555702330196022,
    0.5349976198870972,  0.5141027441932218,  0.4928981922297841,  0.4713967368259979,  0.4496113296546069,
    0.4275550934302820,  0.4052413140049899,  0.3826834323650899,  0.3598950365349883,  0.3368898533922203,
    0.3136817403988914,  0.2902846772544624,  0.2667127574748985,  0.2429801799032641,  0.2191012401568700,
    0.1950903220161286,  0.1709618887603012,  0.1467304744553618,  0.1224106751992163,  0.0980171403295608,
    0.0735645635996677,  0.0490676743274180,  0.0245412285229123,  0.0000000000000001,  -0.0245412285229121,
    -0.0490676743274177, -0.0735645635996675, -0.0980171403295606, -0.1224106751992161, -0.1467304744553616,
    -0.1709618887603010, -0.1950903220161284, -0.2191012401568698, -0.2429801799032638, -0.2667127574748983,
    -0.2902846772544621, -0.3136817403988912, -0.3368898533922201, -0.3598950365349881, -0.3826834323650897,
    -0.4052413140049897, -0.4275550934302818, -0.4496113296546067, -0.4713967368259976, -0.4928981922297839,
    -0.5141027441932216, -0.5349976198870969, -0.5555702330196020, -0.5758081914178453, -0.5956993044924332,
    -0.6152315905806267, -0.6343932841636453, -0.6531728429537765, -0.6715589548470184, -0.6895405447370668,
    -0.7071067811865475, -0.7242470829514668, -0.7409511253549589, -0.7572088465064842, -0.7730104533627367,
    -0.7883464276266059, -0.8032075314806451, -0.8175848131515838, -0.8314696123025452, -0.8448535652497070,
    -0.8577286100002720, -0.8700869911087113, -0.8819212643483549, -0.8932243011955152, -0.9039892931234431,
    -0.9142097557035305, -0.9238795325112865, -0.9329927988347390, -0.9415440651830208, -0.9495281805930367,
    -0.9569403357322088, -0.9637760657954398, -0.9700312531945440, -0.9757021300385285, -0.9807852804032303,
    -0.9852776423889411, -0.9891765099647809, -0.9924795345987101, -0.9951847266721969, -0.9972904566786902,
    -0.9987954562051724, -0.9996988186962042, -1.0000000000000000, -0.9996988186962042, -0.9987954562051724,
    -0.9972904566786902, -0.9951847266721969, -0.9924795345987101, -0.9891765099647809, -0.9852776423889412,
    -0.9807852804032304, -0.9757021300385286, -0.9700312531945440, -0.9637760657954400, -0.9569403357322089,
    -0.9495281805930368, -0.9415440651830209, -0.9329927988347391, -0.9238795325112866, -0.9142097557035306,
    -0.9039892931234433, -0.8932243011955153, -0.8819212643483550, -0.8700869911087115, -0.8577286100002722,
    -0.8448535652497072, -0.8314696123025455, -0.8175848131515840, -0.8032075314806453, -0.7883464276266061,
    -0.7730104533627369, -0.7572088465064846, -0.7409511253549591, -0.7242470829514670, -0.7071067811865477,
    -0.6895405447370672, -0.6715589548470187, -0.6531728429537771, -0.6343932841636459, -0.6152315905806274,
    -0.5956993044924332, -0.5758081914178452, -0.5555702330196022, -0.5349976198870973, -0.5141027441932219,
    -0.4928981922297843, -0.4713967368259979, -0.4496113296546070, -0.4275550934302825, -0.4052413140049904,
    -0.3826834323650904, -0.3598950365349880, -0.3368898533922200, -0.3136817403988915, -0.2902846772544625,
    -0.2667127574748986, -0.2429801799032642, -0.2191012401568702, -0.1950903220161287, -0.1709618887603018,
    -0.1467304744553624, -0.1224106751992160, -0.0980171403295605, -0.0735645635996674, -0.0490676743274181,
    -0.0245412285229124};
} // namespace

double MurimCoreMath::Clamp(double Value, double MinValue, double MaxValue)
{
	if (!IsFiniteDouble(Value))
	{
		return MinValue;
	}
	if (Value < MinValue)
	{
		return MinValue;
	}
	if (Value > MaxValue)
	{
		return MaxValue;
	}
	return Value;
}

double MurimCoreMath::Lerp(double A, double B, double Alpha)
{
	return A + (B - A) * Alpha;
}

double MurimCoreMath::Smoothstep01(double T)
{
	const double Clamped = Clamp(T, 0.0, 1.0);
	return Clamped * Clamped * (3.0 - 2.0 * Clamped);
}

double MurimCoreMath::Smootherstep01(double T)
{
	const double C = Clamp(T, 0.0, 1.0);
	return C * C * C * (C * (6.0 * C - 15.0) + 10.0);
}

double MurimCoreMath::RationalDampAlpha(double FrameDt, double Tau)
{
	if (FrameDt <= 0.0)
	{
		return 0.0;
	}
	if (Tau <= 0.0)
	{
		return 1.0;
	}
	return FrameDt / (FrameDt + Tau);
}

double MurimCoreMath::MoveTowards(double Current, double Target, double MaxDelta)
{
	if (MaxDelta <= 0.0)
	{
		return Current;
	}
	const double Diff = Target - Current;
	if (Diff > MaxDelta)
	{
		return Current + MaxDelta;
	}
	if (Diff < -MaxDelta)
	{
		return Current - MaxDelta;
	}
	return Target;
}

double MurimCoreMath::WrapAngle360(double AngleDeg)
{
	if (!FMath::IsFinite(AngleDeg))
	{
		return 0.0;
	}
	double Wrapped = FMath::Fmod(AngleDeg, 360.0);
	if (Wrapped < 0.0)
	{
		Wrapped += 360.0;
	}
	if (Wrapped >= 360.0)
	{
		Wrapped = 0.0;
	}
	return Wrapped;
}

double MurimCoreMath::ShortestAngleDeltaDeg(double FromDeg, double ToDeg)
{
	double Delta = WrapAngle360(ToDeg) - WrapAngle360(FromDeg);
	if (Delta > 180.0)
	{
		Delta -= 360.0;
	}
	else if (Delta < -180.0)
	{
		Delta += 360.0;
	}
	return Delta;
}

bool MurimCoreMath::IsFiniteDouble(double Value)
{
	return FMath::IsFinite(Value);
}

bool MurimCoreMath::IsFiniteColor(const FMurimLinearColor& Color)
{
	return FMath::IsFinite(Color.R) && FMath::IsFinite(Color.G) && FMath::IsFinite(Color.B) && FMath::IsFinite(Color.A);
}

double MurimCoreMath::LutSinNormalized(double Turns01)
{
	if (!FMath::IsFinite(Turns01))
	{
		return 0.0;
	}
	double Wrapped = FMath::Fmod(Turns01, 1.0);
	if (Wrapped < 0.0)
	{
		Wrapped += 1.0;
	}
	if (Wrapped >= 1.0)
	{
		Wrapped = 0.0;
	}
	const double Scaled = Wrapped * static_cast<double>(GLutSize);
	const int32 Index0 = static_cast<int32>(Scaled) & (GLutSize - 1);
	const int32 Index1 = (Index0 + 1) & (GLutSize - 1);
	const double Frac = Scaled - static_cast<double>(static_cast<int32>(Scaled));
	return Lerp(GSineLut256[Index0], GSineLut256[Index1], Frac);
}

double MurimCoreMath::LutCosNormalized(double Turns01)
{
	return LutSinNormalized(Turns01 + 0.25);
}

double MurimCoreMath::LutSinDeg(double AngleDeg)
{
	return LutSinNormalized(AngleDeg / 360.0);
}

double MurimCoreMath::LutCosDeg(double AngleDeg)
{
	return LutCosNormalized(AngleDeg / 360.0);
}

double MurimCoreMath::Atan2Deg(double Y, double X)
{
	if (!FMath::IsFinite(X) || !FMath::IsFinite(Y) || (X == 0.0 && Y == 0.0))
	{
		return 0.0;
	}
	auto AtanUnitRad = [](double U) -> double
	{
		constexpr double Tan15 = 0.2679491924311227;
		constexpr double Tan30 = 0.57735026918962576;
		constexpr double PiOver6 = 0.5235987755982989;
		double Offset = 0.0;
		double Z = U;
		if (U > Tan15)
		{
			Z = (U - Tan30) / (1.0 + Tan30 * U);
			Offset = PiOver6;
		}
		const double Z2 = Z * Z;
		const double Poly = Z * (1.0 + Z2 * (-1.0 / 3.0 + Z2 * (1.0 / 5.0 + Z2 * (-1.0 / 7.0 + Z2 / 9.0))));
		return Offset + Poly;
	};
	constexpr double RadToDeg = 57.29577951308232;
	constexpr double HalfPi = 1.5707963267948966;
	constexpr double Pi = 3.1415926535897932;

	const double AbsX = X < 0.0 ? -X : X;
	const double AbsY = Y < 0.0 ? -Y : Y;
	double BaseRad = (AbsX >= AbsY) ? AtanUnitRad(AbsY / AbsX) : (HalfPi - AtanUnitRad(AbsX / AbsY));
	if (X < 0.0)
	{
		BaseRad = Pi - BaseRad;
	}
	if (Y < 0.0)
	{
		BaseRad = -BaseRad;
	}
	return BaseRad * RadToDeg;
}

void MurimCoreMath::DirectionToYawPitchDeg(const FMurimVec3& Dir, double& OutYawDeg, double& OutPitchDeg)
{
	const FMurimVec3 N = Normalize3D(Dir.X, Dir.Y, Dir.Z);
	OutYawDeg = WrapAngle360(Atan2Deg(N.Y, N.X));
	const double Horiz = FMath::Sqrt(N.X * N.X + N.Y * N.Y);
	OutPitchDeg = Atan2Deg(N.Z, Horiz);
}

FMurimVec2 MurimCoreMath::Normalize2D(double X, double Y, double FallbackX, double FallbackY)
{
	const double LenSq = X * X + Y * Y;
	if (!IsFiniteDouble(LenSq) || LenSq <= 1e-12)
	{
		return FMurimVec2{FallbackX, FallbackY};
	}
	const double InvLen = 1.0 / FMath::Sqrt(LenSq);
	return FMurimVec2{X * InvLen, Y * InvLen};
}

FMurimVec3 MurimCoreMath::Normalize3D(double X, double Y, double Z, double FallbackZ)
{
	const double LenSq = X * X + Y * Y + Z * Z;
	if (!IsFiniteDouble(LenSq) || LenSq <= 1e-12)
	{
		return FMurimVec3{0.0, 0.0, FallbackZ};
	}
	const double InvLen = 1.0 / FMath::Sqrt(LenSq);
	return FMurimVec3{X * InvLen, Y * InvLen, Z * InvLen};
}
