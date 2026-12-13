#include "MurimDistrictModel.h"
#include "MurimConfigValidator.h"

FMurimDistrictsConfig FMurimDistrictsConfig::MakeCompiledDefaults()
{
	FMurimDistrictsConfig Out;
	Out.SchemaVersion = 1;
	Out.DistrictHysteresisCm = 150.0;
	Out.Districts = {
	    {EMurimDistrictId::D1_TwinFordWharves, TEXT("Twin-Ford Wharves & Timber Docks"), -25500.0, -8000.0, -28000.0,
	     16000.0, -16750.0, -6000.0},
	    {EMurimDistrictId::D2_CanalMarket, TEXT("Canal Market & Arch Bridges"), -8000.0, 6500.0, -14500.0, 16000.0,
	     -750.0, 750.0},
	    {EMurimDistrictId::D3_GuildCustoms, TEXT("Guild & Maritime Customs Quarter"), -8000.0, 15000.0, -28000.0,
	     -14500.0, 3500.0, -21250.0},
	    {EMurimDistrictId::D4_LanternTeahouse, TEXT("Lantern & Grand Teahouse Street"), 6500.0, 15000.0, -14500.0,
	     16000.0, 10750.0, 750.0},
	    {EMurimDistrictId::D5_TerracedResidential, TEXT("Terraced Residential Lanes"), 15000.0, 23500.0, -28000.0,
	     16000.0, 19250.0, -6000.0},
	    {EMurimDistrictId::D6_HarborShrine, TEXT("Harbor Shrine & Signal Tower"), -25500.0, 23500.0, 16000.0,
	     28000.0, -1000.0, 22000.0},
	};
	return Out;
}

FMurimDistrictModel::FMurimDistrictModel(const FMurimDistrictsConfig& InConfig)
{
	Configure(InConfig);
}

void FMurimDistrictModel::Configure(const FMurimDistrictsConfig& InConfig)
{
	Config = InConfig;
	MurimConfigValidator::ValidateDistrictsConfig(Config);
	ResetToSessionStart();
}

void FMurimDistrictModel::ResetToSessionStart()
{
	CurrentDistrict = EMurimDistrictId::D1_TwinFordWharves;
	bHasCurrentDistrict = false;
}

EMurimDistrictId FMurimDistrictModel::ResolveDistrict(double XCm, double YCm)
{
	if (bHasCurrentDistrict)
	{
		for (const FMurimDistrictRect& R : Config.Districts)
		{
			if (R.Id == CurrentDistrict)
			{
				const double H = Config.DistrictHysteresisCm;
				if (XCm >= R.MinXCm - H && XCm <= R.MaxXCm + H && YCm >= R.MinYCm - H && YCm <= R.MaxYCm + H)
				{
					return CurrentDistrict;
				}
				break;
			}
		}
	}

	CurrentDistrict = ResolveDistrictStateless(XCm, YCm);
	bHasCurrentDistrict = true;
	return CurrentDistrict;
}

EMurimDistrictId FMurimDistrictModel::ResolveDistrictStateless(double XCm, double YCm) const
{
	for (const FMurimDistrictRect& R : Config.Districts)
	{
		if (XCm >= R.MinXCm && XCm <= R.MaxXCm && YCm >= R.MinYCm && YCm <= R.MaxYCm)
		{
			return R.Id;
		}
	}

	// Nearest-centroid defensive fallback outside playable rectangle
	double BestDistSq = 1e30;
	EMurimDistrictId BestId = EMurimDistrictId::D1_TwinFordWharves;
	for (const FMurimDistrictRect& R : Config.Districts)
	{
		const double Dx = XCm - R.CentroidXCm;
		const double Dy = YCm - R.CentroidYCm;
		const double DistSq = Dx * Dx + Dy * Dy;
		if (DistSq < BestDistSq)
		{
			BestDistSq = DistSq;
			BestId = R.Id;
		}
	}
	return BestId;
}

FString FMurimDistrictModel::GetDistrictDisplayName(EMurimDistrictId DistrictId) const
{
	for (const FMurimDistrictRect& R : Config.Districts)
	{
		if (R.Id == DistrictId)
		{
			return R.DisplayName;
		}
	}
	return TEXT("Twin-Ford Wharves & Timber Docks");
}
