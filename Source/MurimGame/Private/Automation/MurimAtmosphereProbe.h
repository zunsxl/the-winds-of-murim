#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING
class FJsonObject;
class UWorld;

namespace MurimAtmosphereProbe
{
// Synchronous, temporary companion lane. The caller owns capture identity and file output.
bool Measure(UWorld& World, FJsonObject& Record, FString& Failure);
} // namespace MurimAtmosphereProbe
#endif
