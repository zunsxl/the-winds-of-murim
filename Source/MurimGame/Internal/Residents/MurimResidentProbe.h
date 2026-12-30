#pragma once

#include "MurimResidentStepModel.h"
#include "Residents/MurimFooting.h"

class AActor;

/** The drawn floor below the soles of one resident, for the step model. Where nothing is found, the actor's height. */
class MURIMGAME_API FMurimResidentProbe : public IMurimResidentGround
{
public:
	explicit FMurimResidentProbe(const AActor& Walker);
	virtual FMurimResidentGround SoleAt(const FVector& PlaceCm, double AheadDeg,
	                                    const FMurimResidentShoe& Shoe) const override;
	virtual double HeightAt(const FVector& PlaceCm) const override;

private:
	struct FContact;
	FContact Touch(const FVector& PlaceCm, const FVector& Ahead, const FMurimResidentShoe& Shoe) const;

	FMurimFooting Footing;
	double FeetZ = 0.0;
};
