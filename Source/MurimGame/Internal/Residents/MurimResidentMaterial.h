#pragma once

#include "CoreTypes.h"

// Custom primitive data on the residents' skeletal meshes. The importer verifies the matching graph inputs.
namespace MurimResidentMaterial
{
inline constexpr int32 ExposureSlot = 0;
inline constexpr int32 ShutSlot = 1;
inline constexpr int32 GarmentSlot = 2;
inline constexpr int32 AsideSlot = 3; // The person's number while load and tools are off the body, otherwise 0
inline constexpr int32 SeatSlot = 4;  // Six: top height, middle x and y, half sizes along and across, yaw. 0 is no seat
// How far trouser legs draw in under a closed skirt, and how far clothes step back behind each other along the line of
// sight. 0 in the delivered stance and walk, 1 in every other move. The things in the hands take the same share.
inline constexpr int32 SlimSlot = 10;
inline constexpr int32 PersonSlot = 11; // The person's number, set once. A thing has none and steps with the hands
// Permanent look: three linear RGB dyes, hair, weather, wear, load and model (0 restores the original).
inline constexpr int32 LookSlot = PersonSlot + 1;
inline constexpr int32 LookCount = 14;
static_assert(LookSlot == 12 && LookSlot + LookCount == 26);
} // namespace MurimResidentMaterial
