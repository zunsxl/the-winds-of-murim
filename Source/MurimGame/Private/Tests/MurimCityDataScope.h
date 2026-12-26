#pragma once

#include "Core/MurimConfigFileLoader.h"

/** Pins the city data set for one test and restores the previous choice afterwards. */
struct FMurimScopedCityData
{
	explicit FMurimScopedCityData(EMurimCityData City) : Previous(UMurimConfigFileLoader::GetActiveCityData())
	{
		UMurimConfigFileLoader::SetActiveCityData(City);
	}
	~FMurimScopedCityData()
	{
		UMurimConfigFileLoader::SetActiveCityData(Previous);
	}
	FMurimScopedCityData(const FMurimScopedCityData&) = delete;
	FMurimScopedCityData& operator=(const FMurimScopedCityData&) = delete;

private:
	EMurimCityData Previous;
};
