#include "World/MurimDoorRegistrySubsystem.h"
#include "Components/BoxComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "World/MurimDoorActor.h"

void UMurimDoorRegistrySubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	UMurimConfigFileLoader::SelectCityDataForWorld(GetWorld());
	EnsureOpenStorefrontsLoaded();
}

void UMurimDoorRegistrySubsystem::EnsureOpenStorefrontsLoaded() const
{
	if (bOpenStorefrontsLoaded)
	{
		return;
	}
	bOpenStorefrontsLoaded = true;
	UMurimConfigFileLoader::LoadShuangjinOpenStorefrontBuildingIds(OpenStorefrontBuildingIds);
}

#if !UE_BUILD_SHIPPING
void UMurimDoorRegistrySubsystem::SetOpenStorefrontBuildingIdsForTest(const TSet<FString>& InBuildingIds)
{
	OpenStorefrontBuildingIds = InBuildingIds;
	bOpenStorefrontsLoaded = true;
}
#endif

bool UMurimDoorRegistrySubsystem::IsOpenStorefrontId(const FString& BuildingOrDoorId) const
{
	if (BuildingOrDoorId.IsEmpty())
	{
		return false;
	}
	EnsureOpenStorefrontsLoaded();
	if (OpenStorefrontBuildingIds.Contains(BuildingOrDoorId))
	{
		return true;
	}
	const int32 DoorIdx = BuildingOrDoorId.Find(TEXT("_Door_"));
	if (DoorIdx > 0)
	{
		return OpenStorefrontBuildingIds.Contains(BuildingOrDoorId.Left(DoorIdx));
	}
	return false;
}

bool UMurimDoorRegistrySubsystem::IsOpenStorefrontAperture(const AMurimDoorActor* Door) const
{
	if (!Door)
	{
		return false;
	}
	if (Door->ActorHasTag(MurimSceneTags::OpenStorefront))
	{
		return true;
	}
	// The crossings tables list real leaves only, and a shop there may have a door beside its open counter.
	if (UMurimConfigFileLoader::GetActiveCityData() == EMurimCityData::Crossings)
	{
		return false;
	}
	const FString& DoorId = Door->GetDoorId();
	const FString& BuildingId = Door->GetBuildingId();
	const bool bIsOpenStorefrontBuilding = IsOpenStorefrontId(BuildingId) || IsOpenStorefrontId(DoorId);
	if (!bIsOpenStorefrontBuilding)
	{
		return false;
	}
	// DEC-123 / v0.2.2 §2.1: OpenStorefront buildings still have valid working [E] upper-floor/backroom doors;
	// strictly exclude only the ground-floor primary storefront bay aperture.
	if (DoorId.Contains(TEXT("_UpperDoor_"), ESearchCase::IgnoreCase) ||
	    DoorId.Contains(TEXT("_BackDoor_"), ESearchCase::IgnoreCase) ||
	    DoorId.Contains(TEXT("_InteriorDoor_"), ESearchCase::IgnoreCase))
	{
		return false;
	}
	return true;
}

void UMurimDoorRegistrySubsystem::RegisterDoor(AMurimDoorActor* Door)
{
	if (!Door)
	{
		return;
	}
	if (IsOpenStorefrontAperture(Door))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Rejected OpenStorefront non-door aperture '%s' (Building='%s')."),
		       *Door->GetDoorId(), *Door->GetBuildingId());
		if (UBoxComponent* HitBox = Door->GetInteractHitBox())
		{
			HitBox->SetCollisionResponseToChannel(ECC_MurimInteractable, ECR_Ignore);
			HitBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		return;
	}
	for (const TWeakObjectPtr<AMurimDoorActor>& Existing : RegisteredDoors)
	{
		if (Existing.Get() == Door)
		{
			if (Door->NeedsStep() || !Door->GetDoorModel().IsFullyClosed())
			{
				MarkDoorActive(Door);
			}
			return;
		}
	}
	RegisteredDoors.Add(Door);
	if (Door->NeedsStep() || !Door->GetDoorModel().IsFullyClosed())
	{
		MarkDoorActive(Door);
	}
}

void UMurimDoorRegistrySubsystem::MarkDoorActive(AMurimDoorActor* Door)
{
	if (!Door)
	{
		return;
	}
	bool bIsRegistered = false;
	for (const TWeakObjectPtr<AMurimDoorActor>& Existing : RegisteredDoors)
	{
		if (Existing.Get() == Door)
		{
			bIsRegistered = true;
			break;
		}
	}
	if (!bIsRegistered)
	{
		return;
	}
	for (const TWeakObjectPtr<AMurimDoorActor>& Active : ActiveDoors)
	{
		if (Active.Get() == Door)
		{
			return;
		}
	}
	ActiveDoors.Add(Door);
}

void UMurimDoorRegistrySubsystem::UnregisterDoor(AMurimDoorActor* Door)
{
	const auto ShouldRemove = [Door](const TWeakObjectPtr<AMurimDoorActor>& Ptr)
	{ return !Ptr.IsValid() || Ptr.Get() == Door; };
	RegisteredDoors.RemoveAll(ShouldRemove);
	ActiveDoors.RemoveAll(ShouldRemove);
}

void UMurimDoorRegistrySubsystem::StepAllDoors(float DeltaSeconds, bool bPaused, AMurimGhostCamera* ActiveCamera,
                                               double DoorNudgeMarginCm)
{
	if (bPaused || ActiveDoors.IsEmpty())
	{
		return;
	}
	StepActiveDoors([&](AMurimDoorActor& Door) { Door.StepDoor(DeltaSeconds, false, ActiveCamera, DoorNudgeMarginCm); });
}

void UMurimDoorRegistrySubsystem::StepAllDoors(float DeltaSeconds, bool bPaused, const FMurimDoorBody& Body)
{
	if (bPaused || ActiveDoors.IsEmpty())
	{
		return;
	}
	StepActiveDoors([&](AMurimDoorActor& Door) { Door.StepDoor(DeltaSeconds, false, Body); });
}

void UMurimDoorRegistrySubsystem::StepActiveDoors(TFunctionRef<void(AMurimDoorActor&)> Visit)
{
	for (int32 Idx = ActiveDoors.Num() - 1; Idx >= 0; --Idx)
	{
		AMurimDoorActor* Door = ActiveDoors[Idx].Get();
		if (!Door)
		{
			ActiveDoors.RemoveAtSwap(Idx, EAllowShrinking::No);
			continue;
		}
		Visit(*Door);
		if (!Door->NeedsStep())
		{
			ActiveDoors.RemoveAtSwap(Idx, EAllowShrinking::No);
		}
	}
}

void UMurimDoorRegistrySubsystem::ResetAllDoorsToClosed()
{
	RegisteredDoors.RemoveAll([](const TWeakObjectPtr<AMurimDoorActor>& Ptr) { return !Ptr.IsValid(); });
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			Door->ResetDoorToClosed();
		}
	}
	ActiveDoors.Reset();
}

AMurimDoorActor* UMurimDoorRegistrySubsystem::FindDoorById(const FString& DoorId) const
{
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			if (Door->GetDoorId() == DoorId)
			{
				return Door;
			}
		}
	}
	return nullptr;
}

TArray<AMurimDoorActor*> UMurimDoorRegistrySubsystem::GetRegisteredDoors() const
{
	TArray<AMurimDoorActor*> Out;
	Out.Reserve(RegisteredDoors.Num());
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			Out.Add(Door);
		}
	}
	return Out;
}
