#pragma once

#include "CoreMinimal.h"
#include "MurimCultivationTypes.h"

class UMurimCultivationSubsystem;
class AMurimHeroCharacter;

/** The live hero's HUD. An absent path has no gauge. Zero is a trained but depleted path. */
struct MURIMGAME_API FMurimLotusGuard
{
	float Health = 1.0f;
	TOptional<float> Reserves[3];
	TOptional<EMurimCultivationPath> ReadyTrial;
	bool bFatigued = false;
	float Opacity = 1.0f;

	void Sync(const AMurimHeroCharacter& Hero, UMurimCultivationSubsystem* Cultivation, float DeltaSeconds);
	float PetalLight(int32 Index) const
	{
		return FMath::Clamp(Health * 8.0f - Index, 0.0f, 1.0f);
	}

private:
	float QuietTravelSeconds = 0.0f;
};
