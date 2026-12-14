#include "World/MurimCityFallbackDataActor.h"

AMurimCityFallbackDataActor::AMurimCityFallbackDataActor()
{
	PrimaryActorTick.bCanEverTick = false;
	SetCanBeDamaged(false);
#if WITH_EDITORONLY_DATA
	bIsSpatiallyLoaded = false;
#endif
}

void AMurimCityFallbackDataActor::ExtractBuildingShelters(TArray<FMurimBuildingShelterSpec>& OutShelters) const
{
	OutShelters.Reset();
	OutShelters.Reserve(FallbackCoverBoxes.Num());
	for (const FMurimCookedCoverBoxRecord& Rec : FallbackCoverBoxes)
	{
		FMurimBuildingShelterSpec Spec;
		Spec.Id = Rec.Id;
		Spec.MinXCm = static_cast<float>(Rec.MinCm.X);
		Spec.MinYCm = static_cast<float>(Rec.MinCm.Y);
		Spec.FloorZCm = static_cast<float>(Rec.MinCm.Z);
		Spec.MaxXCm = static_cast<float>(Rec.MaxCm.X);
		Spec.MaxYCm = static_cast<float>(Rec.MaxCm.Y);
		Spec.RoofZCm = static_cast<float>(Rec.MaxCm.Z);
		OutShelters.Add(MoveTemp(Spec));
	}
}
