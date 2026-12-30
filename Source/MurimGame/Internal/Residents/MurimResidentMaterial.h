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
inline constexpr int32 SlimSlot = 10; // How far trouser legs draw in under a closed skirt. 0 in the stance, 1 in every move
inline constexpr int32 PersonSlot = 11; // The person's number, set once
} // namespace MurimResidentMaterial
