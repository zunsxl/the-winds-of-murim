#pragma once

#include "MurimCoreTypes.h"

/**
 * Validates parsed POD configuration structs against schemaVersion and finite bounds.
 * Resets any invalid configuration back to compiled deterministic defaults.
 */
namespace MurimConfigValidator
{
	MURIMCORE_API FMurimConfigValidationResult ValidateValleyBounds(FMurimValleyBoundsConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateCameraConfig(FMurimCameraConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateClockConfig(FMurimClockConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateWeatherConfig(FMurimWeatherConfig& InOutConfig);
}
