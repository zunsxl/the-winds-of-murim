#pragma once

#include "CoreTypes.h"
#include "MurimCoreTypes.h"

/**
 * Deterministic transcendental-free math helpers for MurimCore.
 * Uses algebraic smoothstep, rational damping, minimax arctan, and a 256-entry sine LUT.
 */
namespace MurimCoreMath
{
	/** Clamps Value to [MinValue, MaxValue]; returns MinValue when Value is NaN and MaxValue/MinValue for +/-Inf. */
	MURIMCORE_API double Clamp(double Value, double MinValue, double MaxValue);
	MURIMCORE_API double Lerp(double A, double B, double Alpha);
	MURIMCORE_API double Smoothstep01(double T);
	MURIMCORE_API double Smootherstep01(double T);
	MURIMCORE_API double RationalDampAlpha(double FrameDt, double Tau);
	MURIMCORE_API double MoveTowards(double Current, double Target, double MaxDelta);
	MURIMCORE_API double WrapAngle360(double AngleDeg);
	MURIMCORE_API double ShortestAngleDeltaDeg(double FromDeg, double ToDeg);
	MURIMCORE_API bool IsFiniteDouble(double Value);
	MURIMCORE_API bool IsFiniteColor(const FMurimLinearColor& Color);
	MURIMCORE_API double LutSinNormalized(double Turns01);
	MURIMCORE_API double LutCosNormalized(double Turns01);
	MURIMCORE_API double LutSinDeg(double AngleDeg);
	MURIMCORE_API double LutCosDeg(double AngleDeg);
	MURIMCORE_API double Atan2Deg(double Y, double X);
	MURIMCORE_API void DirectionToYawPitchDeg(const FMurimVec3& Dir, double& OutYawDeg, double& OutPitchDeg);
	MURIMCORE_API FMurimVec2 Normalize2D(double X, double Y, double FallbackX = 1.0, double FallbackY = 0.0);
	MURIMCORE_API FMurimVec3 Normalize3D(double X, double Y, double Z, double FallbackZ = 1.0);
}
