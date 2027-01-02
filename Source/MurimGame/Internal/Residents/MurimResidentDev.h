#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

class FJsonObject;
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
/** Whether the surfaces keep clothes from coming through each other in a move. Off only to see the difference. */
MURIMGAME_API bool HasSurfaceHelp();

/** Both bring their numbers into range and read them back. False means that the switch did not take. */
MURIMGAME_API bool SetFace(const FFace& Face);
MURIMGAME_API bool SetForcedLod(int32 Lod);
/** Apply a catalogue entry and return the standing actor's id on readback, or INDEX_NONE on failure. */
MURIMGAME_API int32 SetLook(UWorld* World, int32 LookId);
MURIMGAME_API void Reset();
/** Brings the cast in at once. False unless all 24 stand, and then OutAbsent names the others. */
MURIMGAME_API bool HasWholeCast(UWorld* World, FString& OutAbsent);
/** At screenshot readback, the named actor's evaluated pose and mesh level. No pose gives no record. */
MURIMGAME_API TSharedPtr<FJsonObject> CaptureState(const UWorld* World, int32 Id);
/** The person nearest to the view with their distance and the detail level the renderer really asks of them. */
MURIMGAME_API FString DescribeNearest(const UWorld* World);
} // namespace MurimResidentDev

#endif
