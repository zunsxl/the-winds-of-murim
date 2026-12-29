#pragma once

#include "MurimCoreTypes.h"
#include "MurimCultivationTypes.h"
#include "MurimHeroTypes.h"

/**
 * Validates parsed POD configuration structs against schemaVersion and finite bounds.
 * Resets any invalid configuration back to compiled deterministic defaults.
 */
namespace MurimConfigValidator
{
	MURIMCORE_API FMurimConfigValidationResult ValidateShuangjinBounds(FMurimShuangjinBoundsConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateGhostCameraConfig(FMurimGhostCameraConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateHeroMovementConfig(FMurimHeroMovementConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateHeroCameraConfig(FMurimHeroCameraConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateCultivationConfig(FMurimCultivationConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateClockConfig(FMurimClockConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateWeatherConfig(FMurimWeatherConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateDistrictsConfig(FMurimDistrictsConfig& InOutConfig);
	MURIMCORE_API FMurimConfigValidationResult ValidateDoorConfig(FMurimDoorConfig& InOutConfig);
}
