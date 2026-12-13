#pragma once

#include "MurimCoreTypes.h"

/**
 * Pure seamless 6-district spatial resolver with 150 cm boundary hysteresis
 * and nearest-centroid defensive fallback (v0.2.0 Overview §2.1, EC-8, T-CORE-16).
 */
class MURIMCORE_API FMurimDistrictModel
{
public:
	explicit FMurimDistrictModel(const FMurimDistrictsConfig& InConfig = FMurimDistrictsConfig::MakeCompiledDefaults());

	void Configure(const FMurimDistrictsConfig& InConfig);
	void ResetToSessionStart();

	/** Resolves active district for (XCm, YCm) with hysteresis against CurrentDistrict. */
	EMurimDistrictId ResolveDistrict(double XCm, double YCm);
	EMurimDistrictId ResolveDistrictStateless(double XCm, double YCm) const;

	FString GetDistrictDisplayName(EMurimDistrictId DistrictId) const;
	const FMurimDistrictsConfig& GetConfig() const { return Config; }
	EMurimDistrictId GetCurrentDistrict() const { return CurrentDistrict; }
	bool HasCurrentDistrict() const { return bHasCurrentDistrict; }

private:
	FMurimDistrictsConfig Config;
	EMurimDistrictId CurrentDistrict = EMurimDistrictId::D1_TwinFordWharves;
	bool bHasCurrentDistrict = false;
};
