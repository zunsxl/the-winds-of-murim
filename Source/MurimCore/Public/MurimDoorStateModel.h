#pragma once

#include "MurimCoreTypes.h"

/**
 * Pure deterministic working door state machine supporting hinged & sliding doors,
 * continuous mid-motion reversal (EC-7), pause freeze (EC-9), Pass Time preservation (EC-12),
 * and fresh-session reset to Closed (EC-16, T-CORE-17).
 */
class MURIMCORE_API FMurimDoorStateModel
{
public:
	explicit FMurimDoorStateModel(EMurimDoorVariant InVariant = EMurimDoorVariant::SingleHinged,
	                              const FMurimDoorConfig& InConfig = FMurimDoorConfig{});

	void Configure(EMurimDoorVariant InVariant, const FMurimDoorConfig& InConfig);
	void ResetToClosed();
	void Toggle();
	void SetTargetState(EMurimDoorTargetState NewTarget);
	void Step(double DeltaSeconds, bool bPaused);

	EMurimDoorVariant GetVariant() const { return Variant; }
	EMurimDoorTargetState GetTargetState() const { return TargetState; }
	double GetOpenAmount01() const { return OpenAmount01; }
	bool IsMoving() const;
	bool IsFullyClosed() const { return OpenAmount01 <= 1e-6 && TargetState == EMurimDoorTargetState::Closed; }
	bool IsFullyOpen() const { return OpenAmount01 >= 1.0 - 1e-6 && TargetState == EMurimDoorTargetState::Open; }
	bool ShouldBlockCollision() const { return OpenAmount01 < 0.85; }

	double GetCurrentYawOffsetDeg() const;
	double GetCurrentSlideOffsetCm() const;
	const TCHAR* GetPromptVerb() const;

private:
	const FMurimDoorVariantConfig& GetVariantConfig() const;

	EMurimDoorVariant Variant = EMurimDoorVariant::SingleHinged;
	FMurimDoorConfig Config;
	EMurimDoorTargetState TargetState = EMurimDoorTargetState::Closed;
	double OpenAmount01 = 0.0;
};
