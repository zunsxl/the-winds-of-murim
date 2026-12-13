#include "MurimDoorStateModel.h"
#include "MurimConfigValidator.h"
#include "MurimCoreMath.h"

FMurimDoorStateModel::FMurimDoorStateModel(EMurimDoorVariant InVariant, const FMurimDoorConfig& InConfig)
{
	Configure(InVariant, InConfig);
}

void FMurimDoorStateModel::Configure(EMurimDoorVariant InVariant, const FMurimDoorConfig& InConfig)
{
	Variant = InVariant;
	Config = InConfig;
	MurimConfigValidator::ValidateDoorConfig(Config);
	ResetToClosed();
}

void FMurimDoorStateModel::ResetToClosed()
{
	TargetState = EMurimDoorTargetState::Closed;
	OpenAmount01 = 0.0;
}

void FMurimDoorStateModel::Toggle()
{
	TargetState = (TargetState == EMurimDoorTargetState::Closed)
	                  ? EMurimDoorTargetState::Open
	                  : EMurimDoorTargetState::Closed;
}

void FMurimDoorStateModel::SetTargetState(EMurimDoorTargetState NewTarget)
{
	TargetState = NewTarget;
}

void FMurimDoorStateModel::Step(double DeltaSeconds, bool bPaused)
{
	if (bPaused)
	{
		return;
	}
	const double ClampedDt = MurimCoreMath::Clamp(DeltaSeconds, 0.0, 0.10);
	if (ClampedDt <= 0.0)
	{
		return;
	}
	const FMurimDoorVariantConfig& VarCfg = GetVariantConfig();
	const double Duration = VarCfg.DurationSec > 1e-4 ? VarCfg.DurationSec : 0.55;
	const double TargetVal = (TargetState == EMurimDoorTargetState::Open) ? 1.0 : 0.0;
	OpenAmount01 = MurimCoreMath::MoveTowards(OpenAmount01, TargetVal, ClampedDt / Duration);
}

bool FMurimDoorStateModel::IsMoving() const
{
	const double TargetVal = (TargetState == EMurimDoorTargetState::Open) ? 1.0 : 0.0;
	const double Diff = TargetVal - OpenAmount01;
	return (Diff > 1e-6) || (Diff < -1e-6);
}

double FMurimDoorStateModel::GetCurrentYawOffsetDeg() const
{
	return OpenAmount01 * GetVariantConfig().OpenAngleDeg;
}

double FMurimDoorStateModel::GetCurrentSlideOffsetCm() const
{
	return OpenAmount01 * GetVariantConfig().SlideDistanceCm;
}

const TCHAR* FMurimDoorStateModel::GetPromptVerb() const
{
	return (TargetState == EMurimDoorTargetState::Open) ? TEXT("Close Door") : TEXT("Open Door");
}

const FMurimDoorVariantConfig& FMurimDoorStateModel::GetVariantConfig() const
{
	const int32 Idx = static_cast<int32>(static_cast<uint8>(Variant));
	return Config.Variants[(Idx >= 0 && Idx < 4) ? Idx : 0];
}
