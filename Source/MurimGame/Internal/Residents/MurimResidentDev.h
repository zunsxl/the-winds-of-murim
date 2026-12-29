#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

class UWorld;

/**
 * Switches for captures and tests, behind the console variables murim.Residents.*. The playtest hook sets the same ones
 * with typed steps. None of it is compiled into Shipping.
 */
namespace MurimResidentDev
{
/** One face for everybody. The look is measured from the way the body faces. */
struct FFace
{
	bool bHold = false;
	double Blink = 0.0; // 0 open, 1 shut
	double LookYawDeg = 0.0;
	double LookPitchDeg = 0.0;
};

/** The held face with every number brought into range. */
MURIMGAME_API FFace GetFace();
/** -1 lets the distance decide. */
MURIMGAME_API int32 GetForcedLod();

/** Both bring their numbers into range and read them back. False means that the switch did not take. */
MURIMGAME_API bool SetFace(const FFace& Face);
MURIMGAME_API bool SetForcedLod(int32 Lod);
MURIMGAME_API void Reset();
/** Brings the whole cast in at once, so that a capture never finds half of it. False when nobody stands here. */
MURIMGAME_API bool HasCast(UWorld* World);
} // namespace MurimResidentDev

#endif
