#include "World/MurimDoorRegistrySubsystem.h"
#include "World/MurimDoorActor.h"

void UMurimDoorRegistrySubsystem::RegisterDoor(AMurimDoorActor* Door)
{
	if (!Door)
	{
		return;
	}
	for (const TWeakObjectPtr<AMurimDoorActor>& Existing : RegisteredDoors)
	{
		if (Existing.Get() == Door)
		{
			return;
		}
	}
	RegisteredDoors.Add(Door);
}

void UMurimDoorRegistrySubsystem::UnregisterDoor(AMurimDoorActor* Door)
{
	RegisteredDoors.RemoveAll(
	    [Door](const TWeakObjectPtr<AMurimDoorActor>& Ptr) { return !Ptr.IsValid() || Ptr.Get() == Door; });
}

void UMurimDoorRegistrySubsystem::StepAllDoors(float DeltaSeconds, bool bPaused, AMurimGhostCamera* ActiveCamera,
                                               double DoorNudgeMarginCm)
{
	bool bHasStale = false;
	for (const TWeakObjectPtr<AMurimDoorActor>& Ptr : RegisteredDoors)
	{
		if (AMurimDoorActor* Door = Ptr.Get())
		{
			Door->StepDoor(DeltaSeconds, bPaused, ActiveCamera, DoorNudgeMarginCm);
		}
		else
		{
			bHasStale = true;
		}
	}
	if (bHasStale)
	{
		RegisteredDoors.RemoveAll([](const TWeakObjectPtr<AMurimDoorActor>& Ptr) { return !Ptr.IsValid(); });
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
